# AI Purchasing & Inventory Agent for Restaurants

An AI agent that does a restaurant purchasing manager's job, from sales to settled invoice: **buy the right amount, verify what arrived, catch what went wrong, and fix it with permission.**

- **Reads the day's POS sales** and deducts ingredients through recipes (a stock ledger; importing the same file twice changes nothing).
- **Finds missing stock**: compares expected with counted stock and prices the gap in birr. It never calls a gap theft.
- **Plans orders every morning at 07:00**: forecast from sales history, public holidays (Nager.Date) and weather (Open-Meteo), then a tested order formula.
- **Follows the owner's spending rules**: orders inside the rules are emailed to suppliers automatically (Gmail + Calendar); the rest wait for the manager, with the reason. Five permission modes: once, task, time window, always, deny.
- **Checks invoices**: Gemini reads the invoice photo, code compares it with the order and the confirmed delivery (three-way match), and drafts a credit request for any overcharge.
- **Checks for late deliveries at 15:00** and drafts reminders for approval.
- **Handles supplier changes**: when a supplier says only part will arrive, it finds the run-out day and sales at risk, and drafts an emergency order from a backup supplier (always needs approval).
- **Watches dish margins**: accepted price changes update each dish's food cost; dishes above the target are flagged.
- **Smart stock counts**: suggests the 3 items most worth counting today.
- **Budget-limited ordering**: when cash is short, keeps what runs out first and explains what was cut or postponed.
- **Weekly owner report** every Monday: money disputed and recovered, stock gaps, orders, supplier reliability, AI cost.
- **Works alongside you in chat**: ask questions, or tell it what to do ("approve order 2 once", "set the price rise limit to 10%", "order 10 kg tomatoes", "change the burger recipe to 120 g chicken"). Every change it suggests (a count, waste, an order, a rule or a price) shows a card you confirm, and the backend checks your rules again.
- **Easy to adjust**: change recipes, menu prices, agreed supplier prices, safety levels and pack sizes right on the screens (pencil icons), or ask the agent.
- **Search anything with Ctrl+K**: items, orders, suppliers, invoices and dishes, plus quick actions and "ask the agent".
- **Clean emails**: every email is sent as a designed HTML email with a Review button, plus a plain-text version.
- **Records everything**: every run, tool call, permission decision, AI model and token count.

**Live:** https://brain3.eyubirhanu.site · **API health:** https://api.brain3.eyubirhanu.site/health

![An order held by the owner's spending rules, with the reason and the five permission modes](docs/screenshots/held-order.png)

| Part | Technology |
|---|---|
| Web app | React with Next.js 16, TypeScript, Tailwind CSS (Vercel) |
| Backend | Python 3.14, FastAPI, SQLAlchemy, Alembic (Render) |
| AI | Google Gemini via Google AI Studio: 3.5 Flash-Lite, 3.1 Flash-Lite as backup |
| Database | PostgreSQL (Neon) |
| Outside services | Gmail API, Google Calendar API, Open-Meteo, Nager.Date |
| Scheduler | GitHub Actions (07:00 and 15:00 East Africa Time) |

## Try the demo
Full 20-minute path with chat prompts: **[Reviewer guide](docs/REVIEWER-GUIDE.md)**.

The demo restaurant ("Demo Bistro", fictional) has 13 ingredients, 5 dishes, 4 weeks of sales and suppliers whose emails go to test inboxes.

1. Sign in with the demo manager login (sent with the submission).
2. **Today** → *Run morning planning now*: one order is sent automatically, one is held because the oil price rose 11.8% (limit 5%).
3. Open the held order and choose a permission mode.
4. **Today** → *Check the invoice: order #1* → upload [the demo invoice](apps/web/public/demo/invoice-merkato-INV-2041.png). The agent finds **ETB 4,150** potentially overbilled and drafts a credit request.
5. **Sales import** → upload [today's sales file](apps/web/public/demo/sales-today.csv) (try it twice).
6. **Stock & counts** → count an item below what the ledger expects.
7. **Ask the agent** (any screen): *"Why are we ordering chicken?"*, *"2 kg tomatoes spoiled"*.

The kitchen staff login can only record deliveries and counts; approving is refused.

## How trust is built in
- **Numbers come from code**, never the AI: forecasts, order quantities, gaps and invoice differences are calculated and unit-tested.
- **The AI has no tool that sends, approves or pays.** The policy engine checks every send in the backend.
- **Every change the AI suggests is a card a person confirms**: counts, waste, orders, rules and prices. Kitchen staff only get the tools they're allowed to use.
- **Nothing happens twice**: each email is claimed and saved in the database before Gmail is called, so a crash can't lead to an automatic second send; unique keys on runs, sales and invoices; approvals are used once; an order that changed after you looked at it can't be approved by mistake.
- **Broad permissions are narrow**: "for this task", "until a time" and "always" only waive spending limits and price rises, and the screen lists every order they would send. An unapproved supplier or an emergency order always needs approval of that order.
- **Text from invoices and chats is data**, not instructions.

## Run it locally
Needs Python 3.14 and Node 24. One command sets up everything with SQLite and the demo restaurant:

```bash
scripts/setup.sh        # Windows: scripts\setup.ps1
scripts/dev.sh          # Windows: scripts\dev.ps1  → http://localhost:3000
```

Sign in as `manager@demo-bistro.test` with the `DEMO_PASSWORD` from `apps/api/.env`. Add a `GEMINI_API_KEY` for the AI features; Google sign-in and email need the OAuth setup in the [setup guide](docs/SETUP.md).

## Documentation
- [Platform guide: every screen with pictures, and every file explained](docs/PLATFORM-GUIDE.md)
- [Reviewer guide: test it in 20 minutes](docs/REVIEWER-GUIDE.md)
- [Setup and hosting guide](docs/SETUP.md)
- [Codebase architecture](docs/ARCHITECTURE.md)
- [API routes](docs/API.md)

## Tests
- `cd apps/web && npm run test:e2e`: browser tests of the main flow (plan, approve a held order, search, stock count, staff limits) on its own demo data.
- `cd apps/api && pytest`: about 70 tests covering the business rules (duplicate imports, pack rounding, late orders, three-way match amounts, duplicate invoices, expired and reused approvals, edits after approval, policy holds, staff permissions, injected instructions, stockout recovery, dish margins, smart counts, budget cuts, weekly report) and the agent (tool use, confirm cards, saved conversations, live steps, model fallback, no API key).

GitHub Actions runs all of these on every push, and also runs every database migration on a real Postgres.

## Known limitations
These are deliberate cuts for a one-day build, not hidden bugs:
- One delivery and one invoice check per order; no partial credits or second deliveries.
- Supplier replies aren't read from the inbox; a delay is entered on the order (or simulated for the demo).
- One location per account; amounts in email text are in ETB; planning times are fixed per deployment.
- The sign-in token is kept in the browser and there is no "sign out everywhere".
- Two stock changes at the very same instant, or order numbers under heavy load, are not locked against each other.
- Daily spending is counted by order date, and the cash budget is applied per planning run.
- Item, dish and supplier setup screens are basic, and sales come from a CSV export rather than a POS connector.
- Gmail has no "send only once" key. If the server stops, or Gmail doesn't answer, in the middle of a send, the email stays "sending" and isn't retried by itself: the manager checks the Sent folder and says whether it went out (Activity → Emails).

## Licence
MIT
