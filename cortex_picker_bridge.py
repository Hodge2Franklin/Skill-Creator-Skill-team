"""
Sub-Skill Team Picker — Cortex bridge.

Serves the HTML prototype AND exposes /pick which calls Snowflake
Cortex AI_CLASSIFY against the catalog for each requested branch.

Setup (one-time):
    pip install flask snowflake-connector-python cryptography

Configure connection — set env vars (defaults match the Snowflake
skill's recorded Websilk setup):

    SF_ACCOUNT          default: IAROQNZ-RL53350
    SF_USER             default: etl_service
    SF_PRIVATE_KEY_PATH (required — path to the .p8 RSA private key)
    SF_PRIVATE_KEY_PASSPHRASE  (optional — if the key is encrypted)
    SF_ROLE             default: ACCOUNTADMIN (override if etl_service has a different role)
    SF_WAREHOUSE        default: WEBSILK_OPS  (Cortex is serverless but the connector still wants one set)
    SF_DATABASE         default: BUSINESS_INTEL
    SF_SCHEMA           default: PUBLIC

Run:
    python cortex_picker_bridge.py

Then open http://localhost:5050 — the HTML is served from the same
origin so there's no CORS hassle, and your Snowflake credentials
stay server-side.
"""

import json
import os
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
import snowflake.connector
from cryptography.hazmat.primitives import serialization

# ---------- catalog ----------
# Same labels and task_descriptions as cortex-picker.sql — single source
# of truth so the SQL artifact and the bridge stay in sync.

CATALOGS = {
    "A": {
        "name": "Branch A — Build team",
        "labels": [
            "Schema and data-model designer",
            "Data-flow designer",
            "Algorithm and computation designer",
            "Quantitative reasoner",
            "Performance tuner",
            "Context researcher",
            "Output grader",
        ],
        "task_description": (
            "Given a description of a software skill we want to build, identify which build-team "
            "specialists are needed. Schema and data-model designer = data architecture, table design, "
            "RBAC, tenancy isolation, governance, semantic layers. Data-flow designer = pipelines, "
            "ingestion, streams, dynamic tables, ETL orchestration, real-time data movement. Algorithm "
            "and computation designer = query logic, agent loops, decision trees, computational reasoning, "
            "multi-turn flows. Quantitative reasoner = statistics, forecasting, probability, ML model "
            "selection, significance testing, numerical methods. Performance tuner = cost optimisation, "
            "latency, scaling, warehouse sizing, indexing. Context researcher = external docs lookup, "
            "MCP scouting, third-party API research. Output grader = correctness verification, "
            "defensibility, grounding, accuracy checks. Always select the minimum set — only the "
            "specialists whose expertise is directly required."
        ),
        # Always included regardless of classifier output:
        "defaults": ["Body author", "Test designer"],
        "default_reasons": {
            "Body author": "every skill needs SKILL.md written",
            "Test designer": "every skill needs realistic eval prompts",
        },
    },
    "B": {
        "name": "Branch B — Functional sub-skills",
        "labels": [
            "Input handler",
            "Output renderer",
            "Quality validator",
            "Recovery handler",
            "Result narrator",
            "State tracker",
            "Decision router",
            "Access guardian",
        ],
        "task_description": (
            "Given a skill description, identify which runtime functional modules the skill needs. "
            "Input handler = parsing files or data, format detection, normalisation, multi-format "
            "ingestion. Output renderer = generating the target output format (docx, JSON, SQL, voice "
            "script, report). Quality validator = correctness checks, schema conformance, business-rule "
            "validation, answer grounding. Recovery handler = graceful degradation, fallback paths, "
            "partial-result handling, retries. Result narrator = explaining what was produced and why, "
            "plain-language summaries. State tracker = multi-turn memory, session context, agent loop "
            "state, conversational continuity. Decision router = branching logic, mode selection, "
            "conditional flow, dispatching between sub-paths. Access guardian = permissions, tenancy "
            "isolation, RBAC, PII redaction, regulated data handling. Pick only the modules whose role "
            "is concretely required by the description."
        ),
        "defaults": ["Transformation core"],
        "default_reasons": {
            "Transformation core": "the central operation the skill exists to perform",
        },
    },
    "C": {
        "name": "Branch C — Domain variants",
        "labels": [
            "Per-platform variants",
            "Per-stack variants",
            "Per-data-source variants",
            "Per-channel variants",
            "Per-audience variants",
            "Per-region variants",
            "Per-industry variants",
            "Per-sensitivity variants",
            "Per-lifecycle variants",
        ],
        "task_description": (
            "Given a skill description, identify which dimensions the skill needs to fork into separate "
            "variants along. Per-platform = cloud platforms AWS/GCP/Azure/on-prem. Per-stack = build "
            "stacks .NET/React/Python/Snowpark. Per-data-source = data planes Snowflake/Postgres/S3/Iceberg. "
            "Per-channel = interfaces voice/email/web/MCP/SMS. Per-audience = readers exec/engineer/"
            "customer/regulator. Per-region = jurisdictions ANZ/US/EU with language and privacy "
            "implications. Per-industry = verticals hospitality/education/financial/healthcare. "
            "Per-sensitivity = data classes including PII or regulated data. Per-lifecycle = stages "
            "discovery/build/operate/decommission. A dimension applies only if the description names "
            "multiple options on that axis OR explicitly invokes the axis (e.g. PII triggers "
            "per-sensitivity). Pick the dominant two at most — combinatorial explosion is the enemy."
        ),
        "defaults": [],
        "default_reasons": {},
        "max_labels": 2,  # branch C cap, per design
    },
}

MAX_SPECIALISTS = 5  # branch A and B cap

# ---------- snowflake connection ----------

def _load_private_key():
    key_path = os.environ.get("SF_PRIVATE_KEY_PATH")
    if not key_path:
        raise RuntimeError(
            "SF_PRIVATE_KEY_PATH not set. Point it at the .p8 file for the etl_service account."
        )
    passphrase = os.environ.get("SF_PRIVATE_KEY_PASSPHRASE")
    with open(key_path, "rb") as f:
        pem = f.read()
    pkey = serialization.load_pem_private_key(
        pem,
        password=passphrase.encode() if passphrase else None,
    )
    return pkey.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )

def _connect():
    return snowflake.connector.connect(
        account=os.environ.get("SF_ACCOUNT", "IAROQNZ-RL53350"),
        user=os.environ.get("SF_USER", "etl_service"),
        private_key=_load_private_key(),
        role=os.environ.get("SF_ROLE", "ACCOUNTADMIN"),
        warehouse=os.environ.get("SF_WAREHOUSE", "WEBSILK_OPS"),
        database=os.environ.get("SF_DATABASE", "BUSINESS_INTEL"),
        schema=os.environ.get("SF_SCHEMA", "PUBLIC"),
    )

# ---------- picker ----------

def _sql_literal(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"

def _classify(cur, intent: str, labels: list, task_description: str) -> list:
    """Call AI_CLASSIFY and return the list of matching labels."""
    labels_sql = "[" + ", ".join(_sql_literal(l) for l in labels) + "]"
    sql = f"""
        SELECT AI_CLASSIFY(
            {_sql_literal(intent)},
            {labels_sql},
            OBJECT_CONSTRUCT(
                'task_description', {_sql_literal(task_description)},
                'multi_label', TRUE
            )
        ) AS picked
    """
    cur.execute(sql)
    row = cur.fetchone()
    if row is None or row[0] is None:
        return []
    payload = row[0] if isinstance(row[0], dict) else json.loads(row[0])
    return payload.get("labels", [])

def pick_for_branches(intent: str, branches: list) -> dict:
    result = {}
    with _connect() as conn:
        with conn.cursor() as cur:
            for branch_key in branches:
                catalog = CATALOGS.get(branch_key)
                if not catalog:
                    continue
                picked = _classify(cur, intent, catalog["labels"], catalog["task_description"])

                # Apply cap
                cap = catalog.get("max_labels", MAX_SPECIALISTS - len(catalog["defaults"]))
                capped = picked[:cap]
                dropped = picked[cap:]

                roster = []
                # Defaults first
                for d in catalog["defaults"]:
                    roster.append({
                        "id": d.lower().replace(" ", "-"),
                        "name": d,
                        "why": catalog["default_reasons"].get(d, ""),
                        "isDefault": True,
                    })
                # Then classifier picks
                for label in capped:
                    roster.append({
                        "id": label.lower().replace(" ", "-"),
                        "name": label,
                        "why": "Cortex AI_CLASSIFY identified this as relevant to the intent",
                        "isDefault": False,
                    })

                result[branch_key] = {
                    "group_name": catalog["name"],
                    "roster": roster,
                    "dropped": dropped,
                    "raw_picks": picked,
                }
    return result

# ---------- flask app ----------

app = Flask(__name__, static_folder=None)
HERE = Path(__file__).parent.resolve()

@app.route("/")
def index():
    return send_from_directory(HERE, "branch-picker-cortex.html")

@app.route("/pick", methods=["POST"])
def pick_endpoint():
    data = request.get_json(force=True)
    intent = (data.get("intent") or "").strip()
    branches = data.get("branches") or []
    if not intent:
        return jsonify({"error": "intent is required"}), 400
    if not branches:
        return jsonify({"error": "branches list is required"}), 400
    try:
        result = pick_for_branches(intent, branches)
        return jsonify({"result": result})
    except Exception as e:
        # Surface the error so the prototype can show it — the whole point of testing.
        return jsonify({"error": str(e), "error_type": type(e).__name__}), 500

@app.route("/health")
def health():
    """Hit this to confirm Snowflake connectivity before opening the UI."""
    try:
        with _connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT CURRENT_VERSION(), CURRENT_ROLE(), CURRENT_WAREHOUSE()")
                row = cur.fetchone()
                return jsonify({
                    "ok": True,
                    "snowflake_version": row[0],
                    "role": row[1],
                    "warehouse": row[2],
                })
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

if __name__ == "__main__":
    print("Cortex picker bridge")
    print(f"  account:   {os.environ.get('SF_ACCOUNT', 'IAROQNZ-RL53350')}")
    print(f"  user:      {os.environ.get('SF_USER', 'etl_service')}")
    print(f"  key file:  {os.environ.get('SF_PRIVATE_KEY_PATH', '(not set — will fail)')}")
    print("  open:      http://localhost:5050")
    print("  health:    http://localhost:5050/health")
    app.run(host="127.0.0.1", port=5050, debug=False)
