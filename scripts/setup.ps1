# One-time local setup (Windows PowerShell): backend venv, demo data on SQLite, web dependencies.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..\apps\api")
python -m venv .venv
.\.venv\Scripts\pip install -q -e ".[dev]"
if (-not (Test-Path .env)) {
  function New-Secret { .\.venv\Scripts\python -c "import secrets; print(secrets.token_urlsafe(32))" }
  (Get-Content .env.example) `
    -replace '^DATABASE_URL=.*', 'DATABASE_URL=sqlite:///./local.db' `
    -replace '^CRON_SECRET=.*', "CRON_SECRET=$(New-Secret)" `
    -replace '^APPROVAL_LINK_SECRET=.*', "APPROVAL_LINK_SECRET=$(New-Secret)" `
    -replace '^DEMO_PASSWORD=.*', "DEMO_PASSWORD=$(New-Secret)" | Set-Content -Encoding utf8 .env
  Write-Host "Created apps/api/.env (SQLite). Add GEMINI_API_KEY for the AI features."
}
.\.venv\Scripts\python -m scripts.seed --reset
Set-Location ..\web
npm ci --silent
if (-not (Test-Path .env.local)) { Copy-Item .env.example .env.local }
Write-Host "Done. Start both apps with: scripts\dev.ps1  (demo password: DEMO_PASSWORD in apps/api/.env)"
