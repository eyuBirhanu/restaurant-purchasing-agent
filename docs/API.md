# API routes

Base URL: `https://api.brain3.eyubirhanu.site` (local: `http://localhost:8000`). All responses are JSON. Errors always use this shape:

```json
{ "error": { "code": "order_not_found", "message": "Order 12 does not exist.", "request_id": "..." } }
```

## Health
| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness and database check. Used by the keep-alive job and Render |

## Inventory
| Method | Path | Purpose |
|---|---|---|
| GET | `/v1/items` | List items with stock, reorder point and status (ok / low / out) |
| POST | `/v1/items` | Create an item |
| PATCH | `/v1/items/{id}` | Update par level, safety stock, pack size |
| POST | `/v1/stock-movements` | Record usage, delivery or correction |
| POST | `/v1/stock-movements/{id}/undo` | Undo a movement |

## Suppliers
| Method | Path | Purpose |
|---|---|---|
| GET | `/v1/suppliers` | List suppliers |
| POST | `/v1/suppliers` | Create a supplier |
| PATCH | `/v1/suppliers/{id}` | Update a supplier |

## Orders
| Method | Path | Purpose |
|---|---|---|
| GET | `/v1/orders` | List orders, filter by status |
| GET | `/v1/orders/{id}` | Order with lines, history and email thread status |
| PATCH | `/v1/orders/{id}` | Edit quantities on a draft |
| POST | `/v1/orders/{id}/approve` | Approve (creates a grant: once / task / window / always) |
| POST | `/v1/orders/{id}/reject` | Reject with a reason |
| POST | `/v1/orders/{id}/mark-delivered` | Record delivery, updates stock |

## Approval links (from the morning email)
| Method | Path | Purpose |
|---|---|---|
| GET | `/v1/approval-links/{token}` | Read what the link would approve (never approves by itself) |
| POST | `/v1/approval-links/{token}/confirm` | Confirm. One use, expires after 24 h |

## Agent
| Method | Path | Purpose |
|---|---|---|
| POST | `/v1/chat` | Send a message to the agent; returns the reply and action cards |
| GET | `/v1/runs` | List agent runs with tokens and duration |
| GET | `/v1/runs/{id}` | Full trace of a run |
| GET | `/v1/activity` | Activity feed |

## Dashboard and settings
| Method | Path | Purpose |
|---|---|---|
| GET | `/v1/dashboard` | Today screen: KPIs, low stock, orders awaiting approval |
| GET / PATCH | `/v1/settings` | Restaurant name, timezone, weekly budget, location |
| GET / POST / DELETE | `/v1/permissions` | Standing permissions (approval grants) |
| GET | `/v1/google/connect` | Start Google sign-in (Gmail + Calendar) |
| GET | `/v1/google/callback` | Google sign-in callback |
| GET | `/v1/google/status` | Connected? Token valid? |

## Scheduler (header `X-Cron-Secret` required)
| Method | Path | Purpose |
|---|---|---|
| POST | `/cron/morning-check` | Forecast, draft orders, email the summary. Safe to repeat |
| POST | `/cron/delivery-followup` | Check replies and late deliveries. Safe to repeat |
