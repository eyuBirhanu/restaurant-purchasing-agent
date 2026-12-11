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
| Web app | Vercel (Hobby) | `https://brain3.eyubirhanu.site` |
| Backend API | Render (Free web service) | `https://api.brain3.eyubirhanu.site` |
| Database | Neon (Free) | private connection string |
| Scheduler | GitHub Actions | calls the backend's `/cron/*` routes |

Both domains are CNAME records at the DNS provider for `eyubirhanu.site`. Vercel and Render both issue HTTPS certificates automatically.

## Backend: `apps/api`

```
apps/api/
├── app/
│   ├── main.py                 creates the app: CORS, routers, error handlers, request IDs
│   ├── core/
│   │   ├── config.py           all settings from environment variables (pydantic-settings)
│   │   ├── db.py               database engine and session
│   │   ├── security.py         cron secret check, signed one-time approval links
│   │   └── errors.py           one error format for the whole API
│   ├── models/                 database tables (SQLAlchemy)
│   ├── schemas/                request and response shapes (Pydantic)
│   ├── api/routes/             HTTP routes, thin: validate → call a service → return
│   ├── services/               use cases: morning check, follow-up, approve, send order
│   ├── domain/                 pure business rules, no I/O: order quantity, forecast factors
│   ├── agent/                  the agent loop, tool definitions, prompts
│   └── integrations/           Gemini, Gmail, Calendar, Open-Meteo, Nager.Date clients
├── migrations/                 Alembic database migrations
├── scripts/seed.py             fictional demo restaurant
└── tests/                      unit tests (domain) and API tests
```

**Rules that keep it clean**
- Routes never talk to outside services directly; they call `services/`.
- `domain/` has no database or network code, so it's fully unit-tested.
- Every integration has timeouts and retries, and is replaceable by a fake in tests.
- The approval gate lives in `services/`, so neither a route nor the agent can skip it.
- Each agent run and tool call is written to `agent_runs` / `activity_log`.

## Web app: `apps/web`

```
apps/web/src/
├── app/
│   ├── (dashboard)/            pages with the sidebar layout
│   │   ├── page.tsx            Today
│   │   ├── chat/               Chat with the agent
│   │   ├── orders/             Orders list and order detail ([id])
│   │   ├── inventory/          Stock levels and items
│   │   ├── suppliers/          Suppliers
│   │   ├── activity/           Agent runs and actions
│   │   └── settings/           Restaurant, budget, permissions, Google connection
│   └── approve/[token]/        page opened from the email approve link (confirm click)
├── components/
│   ├── layout/                 sidebar, top bar, page header
│   └── ui/                     button, card, badge, table, empty state, stat, skeleton
└── lib/
    ├── api.ts                  typed client for the backend
    ├── types.ts                shared types (mirror of backend schemas)
    └── format.ts               money, quantity and date formatting
```

## Data model

`restaurants` · `items` · `suppliers` · `item_suppliers` · `stock_movements` · `purchase_orders` · `po_lines` · `approval_grants` · `approval_links` · `agent_runs` · `activity_log` · `google_credentials`

Order status: `draft → awaiting_approval → approved → sent → confirmed → delivered`, with `late`, `failed`, `rejected` and `cancelled` as side states.
