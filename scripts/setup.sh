#!/usr/bin/env bash
# One-time local setup (macOS/Linux): backend venv, demo data on SQLite, web dependencies.
set -euo pipefail
cd "$(dirname "$0")/.."

cd apps/api
python3 -m venv .venv
.venv/bin/pip install -q -e ".[dev]"
if [ ! -f .env ]; then
  cp .env.example .env
  secret() { .venv/bin/python -c "import secrets; print(secrets.token_urlsafe(32))"; }
  sed -i.bak "s|^DATABASE_URL=.*|DATABASE_URL=sqlite:///./local.db|;s|^CRON_SECRET=.*|CRON_SECRET=$(secret)|;s|^APPROVAL_LINK_SECRET=.*|APPROVAL_LINK_SECRET=$(secret)|;s|^DEMO_PASSWORD=.*|DEMO_PASSWORD=$(secret)|" .env
  rm -f .env.bak
  echo "Created apps/api/.env (SQLite). Add GEMINI_API_KEY for the AI features."
fi
.venv/bin/python -m scripts.seed --reset
cd ../web
npm ci --silent
[ -f .env.local ] || cp .env.example .env.local
echo "Done. Start both apps with: scripts/dev.sh  (demo password: DEMO_PASSWORD in apps/api/.env)"
