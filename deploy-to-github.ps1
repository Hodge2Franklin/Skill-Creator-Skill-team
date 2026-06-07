# ============================================================
# Deploy Skill Creator Application -> GitHub
# Target: https://github.com/Hodge2Franklin/Skill-Creator-Skill-team
#
# Run from PowerShell, from this folder:
#     cd "C:\Users\LukeMiceli\Claude\Projects\Skill Creator Application"
#     .\deploy-to-github.ps1
#
# You'll be prompted for a GitHub Personal Access Token. Generate one
# at: GitHub -> Settings -> Developer settings -> Personal access tokens
#     -> Fine-grained tokens -> "Skill-Creator-Skill-team" repo only,
#        Contents: Read & write, 1-day expiry.
# The token is read interactively (Read-Host -AsSecureString) so it
# never lands in your PowerShell history.
# ============================================================

$ErrorActionPreference = "Stop"
$REPO_URL = "https://github.com/Hodge2Franklin/Skill-Creator-Skill-team.git"
$USER     = "Luke Miceli"
$EMAIL    = "luke.miceli@websilk.com.au"

Write-Host ""
Write-Host "=== Skill Creator Application -> GitHub ===" -ForegroundColor Cyan
Write-Host ""

# --- step 0: clean up any broken .git from the sandbox attempt ---
if (Test-Path .git) {
    Write-Host "Removing previous .git folder (broken init from sandbox)..." -ForegroundColor Yellow
    Remove-Item -Recurse -Force .git
}

# --- step 1: init ---
Write-Host "[1/5] git init" -ForegroundColor Green
git init -b main | Out-Null
git config user.name  $USER
git config user.email $EMAIL

# --- step 2: stage + commit ---
Write-Host "[2/5] staging files" -ForegroundColor Green
git add .
git status --short
Write-Host ""
Write-Host "[3/5] committing" -ForegroundColor Green
git commit -m "Initial: skill-creation workflow, keyword picker, Cortex AI_CLASSIFY picker" | Out-Null

# --- step 3: prompt for token ---
Write-Host "[4/5] paste your GitHub Personal Access Token (input is hidden):" -ForegroundColor Green
$secureToken = Read-Host -AsSecureString
$BSTR        = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureToken)
$token       = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($BSTR)
[System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($BSTR)

if ([string]::IsNullOrWhiteSpace($token)) {
    Write-Host "No token provided. Aborting." -ForegroundColor Red
    exit 1
}

# Embed token in remote URL just for this push, then immediately rewrite to plain URL.
$tokenUrl = $REPO_URL -replace "https://", "https://x-access-token:$token@"
git remote add origin $tokenUrl

# --- step 4: push ---
Write-Host "[5/5] pushing to main..." -ForegroundColor Green
$pushOk = $false
try {
    git push -u origin main
    $pushOk = $true
}
catch {
    Write-Host ""
    Write-Host "Push rejected (likely because the remote has an initial commit from GitHub's UI)." -ForegroundColor Yellow
    Write-Host "Attempting to fetch + rebase + retry..." -ForegroundColor Yellow
    git fetch origin main
    git pull --rebase origin main --allow-unrelated-histories
    git push -u origin main
    $pushOk = $true
}

# Scrub the token out of the remote URL so it doesn't sit in .git/config.
git remote set-url origin $REPO_URL
$token = $null

Write-Host ""
if ($pushOk) {
    Write-Host "Done. Repo: https://github.com/Hodge2Franklin/Skill-Creator-Skill-team" -ForegroundColor Cyan
    Write-Host "Token is no longer stored anywhere. Revoke it on GitHub if you set a long expiry." -ForegroundColor Cyan
} else {
    Write-Host "Push failed. Check the output above." -ForegroundColor Red
}
