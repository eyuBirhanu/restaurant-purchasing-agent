# Codebase architecture

A monorepo with two apps: a Next.js web app and a FastAPI backend. Each part has one job.

```
restaurant-purchasing-agent/
├── apps/
│   ├── web/                    Next.js (React) web app: what the manager sees
│   └── api/                    FastAPI backend: the agent, the rules, the integrations
├── docs/
│   ├── ARCHITECTURE.md         this file
│   ├── API.md                  every HTTP route, request and response
│   └── SETUP.md                local setup, keys, hosting, domains
├── .github/workflows/
│   ├── ci.yml                  lint, type-check and tests on every push
│   ├── morning-check.yml       07:00 daily run (proactive agent)
│   ├── delivery-followup.yml   15:00 daily run
│   └── keep-alive.yml          pings /health so the free server never sleeps during review
├── render.yaml                 backend hosting config (Render)
└── README.md
```

## Hosting and domains

| Part | Host | Address |
|---|---|---|
| Web app | Vercel (Hobby) | your web domain (the live demo link is in the README) |
| Backend API | Render (Free web service) | your API domain |
| Database | Neon (Free) | private connection string |
| Scheduler | GitHub Actions | calls the backend's `/cron/*` routes |

Custom domains are CNAME records at your DNS provider; Vercel and Render both issue HTTPS certificates automatically.

## Backend: `apps/api`

```
apps/api/
├── app/
│   ├── main.py                 creates the app: CORS, routers, error handlers, request IDs
│   ├── core/
│   │   ├── config.py           all settings from environment variables (pydantic-settings)
│   │   ├── db.py               database engine and session
│   │   ├── auth.py             sign-in tokens, demo passwords (scrypt), manager/staff roles
│   │   ├── security.py         cron secret check, signed one-time approval links
│   │   └── errors.py           one error format for the whole API
│   ├── models/                 database tables (SQLAlchemy)
│   ├── api/
│   │   ├── routes/             HTTP routes, thin: check access → call a service → return
│   │   └── serialize.py        rows → JSON
│   └── services/               the business logic
│       ├── ledger.py           stock movements; on_hand is always the sum of the ledger
│       ├── sales_import.py     POS CSV → sales → ingredients used (recipes)
│       ├── counts.py           expected vs counted, gap priced in ETB
│       ├── forecast.py         weekday average × trend × holiday/rain; the order formula
│       ├── external.py         Nager.Date holidays, Open-Meteo weather (cached, optional)
│       ├── policy.py           policy engine + approval gate (5 permission modes)
│       ├── orders.py           drafts, gate → Gmail → Calendar, receipts, edits
│       ├── runs.py             07:00 planning run and 15:00 late-delivery run (once per day)
│       ├── invoices.py         Gemini reads the photo → validation → three-way match → credit
│       ├── agent.py            chat agent: Gemini picks tools, code runs them, every step traced
│       ├── gemini.py           model calls with backup model and token counting
│       ├── mailer.py           every email stored first; idempotency key = never sent twice
│       └── google.py           OAuth, Gmail send, Calendar events over HTTPS
├── migrations/                 Alembic database migrations
├── scripts/seed.py             fictional demo restaurant (ETB)
└── tests/                      business-rule tests and agent tests (fake Gemini, fake mail)
```

**Rules that keep it clean**
- Numbers come from code: forecasts, quantities, gaps and invoice differences are never made up by the AI.
- The AI's tools can read data and prepare cards. Nothing changes until a person confirms a card. **No tool sends, approves or pays.**
- `policy.gate()` runs before every order is emailed, whoever triggered it.
- Every outside call has a timeout and a clear error; Gmail and Gemini are replaced by fakes in tests.
- Runs, sales, invoices and emails each have a unique key, so retries never act twice.

## Web app: `apps/web`

```
apps/web/src/
├── app/
│   ├── login/                  email/password and Google sign-in
│   ├── (dashboard)/            signed-in pages with the sidebar and the "Ask the agent" panel
│   │   ├── page.tsx            Today: money at stake, decisions, deliveries, runs
│   │   ├── plan/               Purchasing plan with the expandable calculation
│   │   ├── orders/             Orders, order detail: permission modes, receipt, invoice upload
│   │   ├── invoices/           Invoice check: photo, three-way match, credit request
│   │   ├── stock/              Stock levels, quick count and waste (phone-friendly), gaps
│   │   ├── sales/              POS sales import, menu and recipes
│   │   ├── suppliers/          Suppliers with agreed and quoted prices
│   │   ├── activity/           Activity feed, agent runs with steps and tokens, emails
│   │   └── settings/           Spending rules, approved suppliers, permissions, Google
│   └── approve/[token]/        page opened from the morning email (preview never approves)
├── components/                 auth gate, chat panel, decision panel, calculation view, ui/
└── lib/                        api client (session token), hooks, types, formatting
```

## Data model

`restaurants` (rules) · `users` (manager/staff) · `suppliers` · `items` · `item_suppliers` (quoted and agreed prices) · `stock_movements` (ledger) · `menu_items` · `recipe_lines` · `sales_imports` · `sales` · `stock_counts` · `purchase_orders` · `po_lines` (with calculation) · `goods_receipts` · `invoices` · `invoice_lines` · `credit_requests` · `approval_grants` · `approval_links` · `outbound_emails` · `agent_runs` · `activity_log` · `google_credentials`

Order status: `draft → awaiting_approval → approved → sent → partly_received / received → closed`, with `rejected` (denied) as a side state. An invoice is `matched`, `disputed` or `review`; a credit request is `draft → sent → credited`.
