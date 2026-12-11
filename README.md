# AI Purchasing & Inventory Agent for Restaurants

An AI agent that does a restaurant purchasing manager's daily work. It checks stock, forecasts demand using weather and public holidays, drafts supplier orders with a tested formula, and emails the manager a summary to approve. After approval it emails the orders to suppliers, books deliveries in Google Calendar, and follows up on late ones. Nothing is sent without permission, and every action is recorded.

**Live:** https://brain3.eyubirhanu.site · **API:** https://api.brain3.eyubirhanu.site/health

| Part | Technology |
|---|---|
| Web app | React with Next.js, TypeScript, Tailwind CSS (Vercel) |
| Backend | Python, FastAPI, SQLAlchemy, Alembic (Render) |
| AI | Google Gemini through Google AI Studio |
| Database | PostgreSQL (Neon) |
| Integrations | Gmail API, Google Calendar API, Open-Meteo, Nager.Date |
| Scheduler | GitHub Actions |

## Documentation
- [Setup and hosting guide](docs/SETUP.md)
- [Codebase architecture](docs/ARCHITECTURE.md)
- [API routes](docs/API.md)

## Status
Project setup is complete: structure, database schema, demo data, UI shell, CI, scheduler and keep-alive workflows. Feature work starts after the design document is approved.
