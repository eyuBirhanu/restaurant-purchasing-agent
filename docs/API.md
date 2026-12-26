# API routes

All `/v1` routes need `Authorization: Bearer <token>` from `POST /v1/auth/login` (or Google sign-in). Errors always look like `{"error": {"code", "message", "request_id"}}`. **M** = owner/manager only; others also allow kitchen staff.

| Method | Path | What it does |
|---|---|---|
| POST | `/v1/auth/login` | Email + password → session token |
| GET | `/v1/auth/me` | Current user and restaurant |
| GET | `/v1/auth/google/start` | Sign in with Google (registered managers only) |
| GET | `/v1/google/connect` · `/status` · POST `/disconnect` | Connect Gmail (send) + Calendar (M) |
| GET | `/v1/dashboard` | Today: money at stake, decisions, deliveries due, runs |
| GET | `/v1/plan` | Live forecast and order quantities (creates nothing) |
| GET | `/v1/items` · `/v1/items/{id}/movements` | Stock levels and the ledger |
| POST | `/v1/movements` | Record waste or staff meals |
| POST · GET | `/v1/counts` | Record a stock count (gap priced in ETB) · list counts |
| POST | `/v1/counts/{id}/resolve` | Explain a gap: recount, waste, staff meal, investigate (M) |
| POST | `/v1/sales/import` | Upload the POS CSV (M) · idempotent by sale id |
| GET | `/v1/sales/imports` · `/v1/menu` · `/v1/suppliers` | Import history, recipes, suppliers and prices |
| GET | `/v1/orders` · `/v1/orders/{id}` | Orders, lines with their calculation, rule checks |
| POST | `/v1/orders/{id}/decision` | Permission: once · task · window · always · deny (M) |
| PATCH | `/v1/orders/{id}/lines` | Edit a quantity; cancels earlier approval (M) |
| POST | `/v1/orders/{id}/retry-send` | Retry an approved order that failed to email (M) |
| POST | `/v1/orders/{id}/receipt` | Confirm what actually arrived |
| POST | `/v1/orders/{id}/invoice` | Upload the invoice photo → three-way match (M) |
| GET | `/v1/invoices` · `/v1/invoices/{id}` · `/image` | Invoice checks and photos |
| PATCH · POST | `/v1/invoices/{id}/credit` · `/credit/send` · `/credit/received` | Edit, approve-and-send (once), mark credited (M) |
| GET · POST | `/v1/approval-links/{token}` · `/confirm` | Review link from the morning email; preview never approves |
| GET · PUT | `/v1/policies` · PUT `/v1/suppliers/{id}/approved` | Spending rules and approved suppliers (M to change) |
| GET · DELETE | `/v1/grants` · `/v1/grants/{id}` | Permissions given; revoke (M) |
| POST | `/v1/agent/chat` | Ask the agent; returns the reply and every step |
| GET | `/v1/agent/runs` | Runs with steps, model and tokens |
| POST | `/v1/agent/run-morning` · `/run-followup` | Run the scheduled jobs now (M) |
| GET | `/v1/activity` · `/v1/emails` · POST `/v1/emails/{id}/send` · `/resolve` | Activity feed, outbox, approve a reminder, settle an interrupted send (M) |
| POST | `/cron/morning-check` · `/cron/delivery-followup` | Scheduler only (`X-Cron-Secret`); once per day each |
| POST | `/v1/orders/{id}/supplier-update` | Supplier reply (simulated in the demo) → run-out day, sales at risk, emergency order (M) |
| GET | `/v1/counts/suggested` | The 3 items most worth counting today |
| GET | `/v1/margins` | Food cost and margin per dish, now and if today's quotes are accepted |
| GET · POST | `/v1/reports/weekly` · `/send` | Weekly owner report; email it now (M) |
| POST | `/v1/agent/actions/{id}/confirm` · `/cancel` | Confirm or cancel an action the agent proposed in chat (same checks as the screens) |
| PATCH | `/v1/items/{id}` | Safety stock, pack size, main supplier (M) |
| PATCH · PUT | `/v1/menu/{id}` · `/v1/menu/{id}/recipe` | Menu price; one recipe line, 0 removes it (M) |
| PATCH | `/v1/suppliers/{id}/prices/{item_id}` | Agreed price (M) |
| POST | `/v1/agent/chat/stream` | Chat with live progress: one JSON event per line (thinking, step, step_done, done) |
| GET · DELETE | `/v1/agent/conversations` · `/{id}` | Saved chats per person; deleting keeps the runs in the audit trail |
| GET | `/v1/search?q=` | Items, orders (by number or supplier), suppliers, invoices and dishes; staff see items and orders |
| GET | `/health` | Server and database status |

## Added in this version

- `POST /v1/suppliers`: add a supplier (manager): name, email, delivery days, approved, item prices.
- `POST /v1/agent/chat/stream`: also sends `delta` events with the answer's words as Gemini writes them; the request may include `page` (the screen the person is on).
