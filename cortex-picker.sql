-- ============================================================
-- Sub-Skill Team Picker — Cortex AI_CLASSIFY backend
-- ============================================================
-- Replace the keyword matcher in branch-picker-prototype.html with
-- semantic classification via Snowflake Cortex AI_CLASSIFY.
--
-- Account:    IAROQNZ-RL53350
-- Warehouse:  none required (Cortex AI_* functions are serverless)
-- Role:       any role with USE AI FUNCTIONS + SNOWFLAKE.CORTEX_USER
--
-- One-time setup (run as ACCOUNTADMIN if not already granted):
--   GRANT USE AI FUNCTIONS ON ACCOUNT TO ROLE <your_role>;
--   GRANT DATABASE ROLE SNOWFLAKE.CORTEX_USER TO ROLE <your_role>;
--
-- The three branches are independent — run any one or all three.
-- Replace the :intent value with whatever Phase 1 intent you want
-- to classify. The Python bridge passes it as a bind variable;
-- when testing in Snowsight, paste your intent into the SET below.
-- ============================================================

SET intent = 'AI concierge for Quest Apartment Hotels across ~163 ANZ properties, both voice and web chat channels. Handles booking inquiries and on-property requests, integrates with their PMS, must run in client''s Snowflake tenancy on AWS Sydney with row-level access control and tenant isolation. Multi-turn agent loop, must explain what it did when asked.';

-- ------------------------------------------------------------
-- Branch A — Build team specialists
-- "Who do we need to construct this skill?"
-- ------------------------------------------------------------
SELECT AI_CLASSIFY(
  $intent,
  [
    'Schema and data-model designer',
    'Data-flow designer',
    'Algorithm and computation designer',
    'Quantitative reasoner',
    'Performance tuner',
    'Context researcher',
    'Output grader'
  ],
  {
    'task_description': 'Given a description of a software skill we want to build, identify which build-team specialists are needed. Schema and data-model designer = data architecture, table design, RBAC, tenancy isolation, governance, semantic layers. Data-flow designer = pipelines, ingestion, streams, dynamic tables, ETL orchestration, real-time data movement. Algorithm and computation designer = query logic, agent loops, decision trees, computational reasoning, multi-turn flows. Quantitative reasoner = statistics, forecasting, probability, ML model selection, significance testing, numerical methods. Performance tuner = cost optimisation, latency, scaling, warehouse sizing, indexing. Context researcher = external docs lookup, MCP scouting, third-party API research. Output grader = correctness verification, defensibility, grounding, accuracy checks. Always select the minimum set — only the specialists whose expertise is directly required.',
    'multi_label': TRUE
  }
) AS branch_a_specialists;

-- ------------------------------------------------------------
-- Branch B — Functional sub-skills (pieces of the runtime)
-- "What modules does the skill itself need?"
-- ------------------------------------------------------------
SELECT AI_CLASSIFY(
  $intent,
  [
    'Input handler',
    'Output renderer',
    'Quality validator',
    'Recovery handler',
    'Result narrator',
    'State tracker',
    'Decision router',
    'Access guardian'
  ],
  {
    'task_description': 'Given a skill description, identify which runtime functional modules the skill needs. Input handler = parsing files or data, format detection, normalisation, multi-format ingestion. Output renderer = generating the target output format (docx, JSON, SQL, voice script, report). Quality validator = correctness checks, schema conformance, business-rule validation, answer grounding. Recovery handler = graceful degradation, fallback paths, partial-result handling, retries. Result narrator = explaining what was produced and why, plain-language summaries. State tracker = multi-turn memory, session context, agent loop state, conversational continuity. Decision router = branching logic, mode selection, conditional flow, dispatching between sub-paths. Access guardian = permissions, tenancy isolation, RBAC, PII redaction, regulated data handling. Pick only the modules whose role is concretely required by the description.',
    'multi_label': TRUE
  }
) AS branch_b_subskills;

-- ------------------------------------------------------------
-- Branch C — Domain variants (splits by context)
-- "Where does the skill need to fork into variants?"
-- ------------------------------------------------------------
SELECT AI_CLASSIFY(
  $intent,
  [
    'Per-platform variants',
    'Per-stack variants',
    'Per-data-source variants',
    'Per-channel variants',
    'Per-audience variants',
    'Per-region variants',
    'Per-industry variants',
    'Per-sensitivity variants',
    'Per-lifecycle variants'
  ],
  {
    'task_description': 'Given a skill description, identify which dimensions the skill needs to fork into separate variants along. Per-platform = cloud platforms AWS/GCP/Azure/on-prem. Per-stack = build stacks .NET/React/Python/Snowpark. Per-data-source = data planes Snowflake/Postgres/S3/Iceberg. Per-channel = interfaces voice/email/web/MCP/SMS. Per-audience = readers exec/engineer/customer/regulator. Per-region = jurisdictions ANZ/US/EU with language and privacy implications. Per-industry = verticals hospitality/education/financial/healthcare. Per-sensitivity = data classes including PII or regulated data. Per-lifecycle = stages discovery/build/operate/decommission. A dimension applies only if the description names multiple options on that axis OR explicitly invokes the axis (e.g. PII triggers per-sensitivity). Pick the dominant two at most — combinatorial explosion is the enemy.',
    'multi_label': TRUE
  }
) AS branch_c_variants;

-- ============================================================
-- Expected output shape (multi-label AI_CLASSIFY)
-- ============================================================
-- Each query returns a single VARIANT column containing an OBJECT:
--   { "labels": [ "Schema and data-model designer", "Algorithm and computation designer", ... ] }
--
-- The Python bridge parses the labels array and renders the roster
-- card the HTML expects.
-- ============================================================
