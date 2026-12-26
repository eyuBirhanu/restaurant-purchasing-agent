# Platform guide: every screen, and the code behind it

This guide is for someone opening the platform for the first time. Part by part, it shows what you see, what it means, what happens when you click, and which files do the work.

**Contents**

1. [What the platform does](#1-what-the-platform-does)
2. [Words you will see](#2-words-you-will-see)
3. [The big picture](#3-the-big-picture)
4. [The screens, one by one](#4-the-screens-one-by-one)
5. [Follow one click through the code](#5-follow-one-click-through-the-code)
6. [Every file and its job](#6-every-file-and-its-job)
7. [The database](#7-the-database)
8. [Questions a new visitor asks](#8-questions-a-new-visitor-asks)

*The pictures come from a local copy with the fictional demo restaurant. Dates and order numbers will be different on your screen.*

---

## 1. What the platform does

A restaurant buys food every day. Someone must decide how much to buy, order it, check what arrived, and check the supplier's bill. This platform does that work, and asks the owner when a decision is needed.

```
 Sales come in  →  Stock goes down  →  Agent plans what to buy  →  Rules are checked
                                                                        │
                                              ┌─────────────────────────┴──────────┐
                                       inside the rules                     outside the rules
                                       order is emailed                     order waits for you
                                              └─────────────────────────┬──────────┘
                                                                        ▼
          Credit request  ←  Bill is checked  ←  Kitchen records what arrived
```

The most important idea: **the AI understands and explains; normal code calculates and decides.**

| Job | Who does it |
|---|---|
| Understand a chat message | AI (Gemini) |
| Read an invoice photo | AI (Gemini) |
| Read a supplier's message | AI (Gemini) |
| Calculate how much to buy | Code |
| Check the spending rules | Code |
| Compare the invoice with the order | Code |
| Approve an order that breaks a rule | A person |

The morning planning uses **no AI at all**. In the picture of the agent runs below, it shows 0 AI tokens.

---

## 2. Words you will see

| Word | Meaning |
|---|---|
| **ETB** | Ethiopian birr, the money used in the demo |
| **Held order** | An order the agent did not send, because it breaks a rule. It waits for the manager |
| **Rules** | Limits the owner sets, for example "ask me above ETB 15,000" |
| **Permission** | The manager's answer to a held order: once, for this task, until a time, always, or deny |
| **Quoted price** | The price the supplier asks today |
| **Agreed price** | The last price the restaurant accepted |
| **Safety level** | The smallest amount the kitchen wants to keep |
| **Pack size** | Suppliers sell in packs. Chicken comes in packs of 5 kg |
| **Lead time** | Days between ordering and delivery |
| **Ledger** | The list of every stock change. Stock is always the sum of this list |
| **Stock gap** | The count on the shelf is lower than the ledger expects |
| **Three-way match** | Comparing three things: ordered, received and billed |
| **Credit request** | An email asking the supplier to give money back |
| **Token** | The unit used to measure AI use |

---

## 3. The big picture

```
  Browser                     Backend                        Database
  apps/web            →       apps/api              →        PostgreSQL
  (Next.js, Vercel)           (FastAPI, Render)              (Neon)
                                   │
        GitHub Actions  ───────────┤  calls it at 07:00 and 15:00
                                   │
                                   ├──→  Gemini             reads text and photos
                                   ├──→  Gmail              sends emails
                                   ├──→  Google Calendar    adds delivery days
                                   ├──→  Open-Meteo         rain forecast
                                   └──→  Nager.Date         public holidays
```

- The **web app** only shows screens and sends requests. It makes no decisions.
- The **backend** does all the work: rules, calculations, emails and AI calls.
- The browser never talks to Gemini, Gmail or the database directly.

Inside the backend, every request follows the same path:

```
 api/routes/     →     services/     →     models/     →     database
 "Who are you?         The real work       The tables
  Are you allowed?"
```

---

## 4. The screens, one by one

### 4.1 Sign in

![Sign in page with the two demo accounts](guide-images/01-login.png)

**What you see.** Two demo accounts. **Use** fills in the email; you type the password.

| Account | Can do |
|---|---|
| Manager | Everything: approve orders, change rules and prices, check invoices |
| Kitchen staff | Record deliveries, stock counts and waste. Cannot approve |

**What happens behind it**
1. The page sends the email and password to `POST /v1/auth/login`.
2. The backend checks the password. The database stores only a scrambled version of it (scrypt), never the password.
3. The backend returns a signed token. The browser keeps it and sends it with every request. It lasts 7 days.
4. After 5 wrong passwords for one email, sign-in is locked for up to 15 minutes.

**Files:** [login-form.tsx](../apps/web/src/app/login/login-form.tsx) · [routes/auth.py](../apps/api/app/api/routes/auth.py) · [core/auth.py](../apps/api/app/core/auth.py)

---

### 4.2 Today: the home screen

![Today before the planning has run](guide-images/02-today-start.png)

**What you see**
- **Left menu:** *Buying* (plan, orders, suppliers), *Checking* (invoices, stock, sales), *Insights* (margins, report, activity). Rules & settings is in the account menu at the top right.
- **Four numbers:** money disputed with suppliers, money recovered, unexplained stock gaps, and orders sent today.
- **Needs your decision:** everything waiting for the manager, biggest money first.
- **Deliveries due** and **Low stock.**
- **Recent agent runs:** what the agent did by itself.

**Why is something already waiting?** The demo starts with one order (#1), delivered this morning with only 17 of 20 kg chicken. So there is an invoice to check and a note for the supplier.

After the planning runs, the same screen looks like this:

![Today after the planning: one order sent, one held](guide-images/08-today-after.png)

One order was sent and one is held. **Show 5 steps** lists exactly what the agent did.

**Buttons**
- **Run planning** (top) does the 07:00 work now.
- **Check late deliveries** does the 15:00 work now: it finds orders that did not arrive and drafts reminder emails.

**What happens behind it.** One request, `GET /v1/dashboard`, collects all of this from the database. Nothing here is written by the AI.

**Files:** [(dashboard)/page.tsx](<../apps/web/src/app/(dashboard)/page.tsx>) · `dashboard()` in [routes/control.py](../apps/api/app/api/routes/control.py) · [services/runs.py](../apps/api/app/services/runs.py)

---

### 4.3 Purchasing plan: how much to buy

![Purchasing plan with the items to order](guide-images/03-plan.png)

**What you see.** The items that will run short, how much to order, and the cost. **All items** shows the rest. Opening this page orders nothing; it only calculates.

Click an item to see the full calculation:

![How the 15 kg of chicken was calculated](guide-images/04-plan-chicken.png)

**The chicken example, step by step**

| Step | Number |
|---|---|
| Expected use per day | 20.1 kg |
| Days to cover (1 until delivery + 1 until the next one) | × 2 |
| Safety buffer | + 4 kg |
| Needed | = 44.2 kg |
| In stock now | − 30 kg |
| Short by | = 14.2 kg |
| Rounded up to packs of 5 kg | **15 kg** |

**Why does the table say "Need 40.2 kg"?** The table shows only what the kitchen will use. The calculation then adds the 4 kg safety buffer: 44.2 kg.

**Where does "20.1 kg per day" come from?**
1. For each coming day, take the average use on the same weekday in the last 4 weeks.
2. Adjust for the trend: the last 7 days compared with the 7 days before (at most 20% up or down).
3. On a public holiday, add 20%.
4. If rain is likely (60% or more), take away 5%.

The holiday and rain percentages are settings the owner can change.

**"3 kg more is on order but won't arrive in time"** is the chicken missing from order #1. The agent does not count on it until it really comes.

**If the weather or holiday service is down,** the plan still works without that adjustment, and the page says so.

**Files:** [plan/page.tsx](<../apps/web/src/app/(dashboard)/plan/page.tsx>) · [calculation.tsx](../apps/web/src/components/calculation.tsx) · [services/forecast.py](../apps/api/app/services/forecast.py) · [services/external.py](../apps/api/app/services/external.py)

---

### 4.4 The planning run

This is the agent's main job. It is scheduled for every morning at 07:00. The manager can also start it with **Run planning** or from the chat.

`morning_run()` in [services/runs.py](../apps/api/app/services/runs.py) does these steps:

| Step | What it does | File |
|---|---|---|
| 1 | Checks that this run did not already happen today | `runs.py` |
| 2 | Replaces undecided orders from the older plan | `runs.py` |
| 3 | Gets holidays and rain | `external.py` |
| 4 | Calculates every item | `forecast.py` |
| 5 | If a cash limit is set, keeps what runs out first | `budget.py` |
| 6 | Makes one order per supplier | `orders.py` |
| 7 | Checks each order against the rules | `policy.py` |
| 8 | Emails the allowed orders; holds the others | `mailer.py` |
| 9 | Emails the summary to the manager, with a Review button for each held order | `mailer.py` |
| 10 | On Mondays, also emails the weekly report | `report.py` |

**How does it start by itself?** [morning-check.yml](../.github/workflows/morning-check.yml) is a GitHub timer. It calls `POST /cron/morning-check` on the backend with a secret key. Without the key, the backend refuses. GitHub timers can be late, so the exact time is not guaranteed.

---

### 4.5 Orders

![List of orders with their status](guide-images/09-orders.png)

**What each status means**

| Status | Meaning |
|---|---|
| needs approval | Held by a rule; waiting for the manager |
| approved | Allowed, but the email has not gone out yet |
| sent | Emailed to the supplier |
| partly received | Arrived, but something is missing |
| received | Everything arrived |
| closed | The invoice was checked and matches |
| rejected | The manager denied it |
| replaced by newer plan | An old undecided order; a new plan took its place |

The **Permission** column shows why the order was allowed: *within rules*, or the manager's permission.

---

### 4.6 A held order and the five permissions

![A held order with the reason and five choices](guide-images/10-held-order.png)

**Why was it held?** Cooking oil went from ETB 220 to ETB 246. That is 11.8% more, and the owner's limit is 5%.

**What is checked before every order is sent**
1. Is automatic sending turned on?
2. Is it an emergency order? (These always ask.)
3. Is the supplier approved?
4. Is the order at or below the limit for one order (ETB 15,000)?
5. Is today's total at or below the daily limit (ETB 40,000)?
6. Did any price rise more than 5%?

**The five choices**

| Choice | What it allows |
|---|---|
| **Allow once** | Only this order, exactly as it is now. If the order is edited, the permission stops working |
| **Allow for this task** | Held orders from the same planning run |
| **Allow until a time** | This supplier, for some hours |
| **Always allow** | This supplier, up to an amount, for spending limits only. A price rise still asks |
| **Deny** | The order is never sent |

"Task" and "until a time" can pass spending limits and price rises only. An unapproved supplier or an emergency order always needs **Allow once**.

If your choice would also send other orders, the screen lists them **before** you confirm.

**"Approving makes ETB 246 the new agreed price"** means the restaurant accepts the new price. From now on, invoices and dish costs use it.

**Files:** [order-detail.tsx](<../apps/web/src/app/(dashboard)/orders/[id]/order-detail.tsx>) · [decision-panel.tsx](../apps/web/src/components/decision-panel.tsx) · [services/policy.py](../apps/api/app/services/policy.py) · [services/orders.py](../apps/api/app/services/orders.py)

---

### 4.7 Ask the agent: the chat

The **Ask the agent** button is on every screen.

![The chat with example questions](guide-images/05-chat-open.png)

You can ask a question. **Show what I did** lists the steps and the AI tokens used:

![The agent answers what needs a decision](guide-images/11-chat-question.png)

Or you can tell it to do something. It never does it directly. It prepares a **card**:

![A card waiting for Confirm](guide-images/12-chat-approve.png)

**Nothing changes until a person presses Confirm.** The amounts and reasons on the card come from the database, not from the AI's words.

**How one message works**
1. The browser sends your message, and which page you are on. That is why "approve this" works on an order page.
2. The backend sends Gemini your message, the instructions, and a list of **tools** it may use.
3. Gemini picks a tool, for example `get_order`. Our code runs it and gives the result back.
4. This repeats, at most 6 rounds, until Gemini writes the answer.
5. If you asked for a change, Gemini uses a `propose_...` tool. This only saves a waiting card.
6. When you press Confirm, the backend runs **the same function as the normal button**, with the same rules.

**What if someone tries to trick it?**

![The agent refuses to ignore the rules](guide-images/13-chat-refuse.png)

The refusal does not depend on the AI behaving well. The AI has no tool that sends or approves. Even a fooled AI could only make a card, and the backend still checks the rules.

**When the AI is not available:** if the main Gemini model is busy, a backup model answers. There is also a limit of 200,000 tokens in 24 hours. After that the chat pauses, and every screen still works by hand.

**Files:** [chat-panel.tsx](../apps/web/src/components/chat-panel.tsx) · [services/agent.py](../apps/api/app/services/agent.py) (the conversation) · [services/actions.py](../apps/api/app/services/actions.py) (makes the cards) · [api/agent_actions.py](../apps/api/app/api/agent_actions.py) (runs a confirmed card) · [services/gemini.py](../apps/api/app/services/gemini.py) (calls the AI)

---

### 4.8 A delivery, and a short delivery

![Order 1: 17 of 20 kg chicken arrived](guide-images/14-order-1.png)

**What you see.** 20 kg chicken was ordered and 17 kg arrived. The agent prepared a note for the supplier; the manager decides whether to send it.

**What happens when a delivery is recorded**
1. Someone enters what arrived for **every** item.
2. Stock goes up by what really arrived, not by what was ordered.
3. If something is missing, a note to the supplier is drafted.
4. The order becomes *received* or *partly received*. Now the invoice can be checked.

**File:** `record_receipt()` in [services/orders.py](../apps/api/app/services/orders.py)

---

### 4.9 Invoice check

On a delivered order, press **Upload invoice photo**.

![The invoice compared with the order and the delivery](guide-images/15-invoice.png)

**What you see.** The photo is on the left. On the right is the three-way match: ordered, received and billed. Red numbers are the problems.

| Item | Problem | Money |
|---|---|---|
| Chicken | 20 kg billed, 17 kg arrived: 3 × 650 | ETB 1,950 |
| Cooking oil | Billed at 280, agreed 220: 60 × 20 | ETB 1,200 |
| Rice | Billed at 160, agreed 120: 40 × 25 | ETB 1,000 |
| **Total** | | **ETB 4,150** |

**What happens behind it**
1. Gemini reads the photo and returns the lines and numbers. This is the only AI step.
2. Code matches each line to an item. "Sunflower oil" on the bill is known as Cooking oil.
3. Code calculates: billed amount − (what arrived × agreed price).
4. If the supplier billed too much, a credit request email is drafted. The manager can edit it, then send it.

**What if the photo is bad or strange?** If the AI's answer can't be read, the app tries once more, then asks for a clearer photo and saves nothing. If the numbers don't add up, a line is unknown, or the supplier's name is different, the invoice is marked for a person to review. The same invoice number uploaded twice is ignored the second time.

**Why did the short-delivery note disappear?** Sending the credit request withdraws it. The credit already covers the missing chicken, so the supplier is not asked twice.

![List of checked invoices](guide-images/16-invoices.png)

**Files:** [invoice-detail.tsx](<../apps/web/src/app/(dashboard)/invoices/[id]/invoice-detail.tsx>) · [services/invoices.py](../apps/api/app/services/invoices.py)

---

### 4.10 The supplier can't deliver everything

Open a **sent** order and press **Simulate supplier reply**.

![Chicken will run out, and an emergency order is ready](guide-images/17-supplier-reply.png)

**What you see.** The supplier can bring only 5 of 15 kg chicken. The agent shows when chicken runs out, how much is missing, and which dishes lose sales. It also prepared an emergency order from another supplier.

**What happens behind it**
1. Gemini reads the message: which item, how much comes, and when the rest comes.
2. Code calculates the stock day by day and finds the day it runs out.
3. Code splits the missing amount between the dishes that use the item.
4. Code picks the cheapest approved supplier who can deliver in time.
5. The emergency order **always** waits for the manager.

**What if the message is not clear?** If it doesn't say how much still comes ("there is a problem with the chicken"), the agent doesn't guess. It asks for the amount, and nothing changes.

**Why "simulate"?** Reading a real inbox needs a special Google permission. In the demo you type the supplier's message yourself. Everything after that is real.

**Files:** [supplier-update.tsx](../apps/web/src/components/supplier-update.tsx) · [services/stockout.py](../apps/api/app/services/stockout.py)

---

### 4.11 Stock & counts

![A beef count that is 2 kg below expected](guide-images/18-stock.png)

**What you see**
- **Count these today:** the 3 items where a mistake would cost the most.
- **Quick count / Waste:** type what is on the shelf, or what was thrown away.
- **Stock gaps:** beef should be 30 kg and 28 kg was counted, so 2 kg is missing: ETB 1,800. The manager picks a reason. The app never calls it theft, because recipes, waste and counting mistakes also cause gaps.
- **Stock levels:** every item. The pencil changes the safety level or pack size.

**How stock works.** Every change is one line in the ledger: opening stock, a sale, a delivery, waste or a count. Stock is the sum of all lines, so you can always see why a number is what it is.

**Files:** [stock/page.tsx](<../apps/web/src/app/(dashboard)/stock/page.tsx>) · [services/ledger.py](../apps/api/app/services/ledger.py) · [services/counts.py](../apps/api/app/services/counts.py)

---

### 4.12 Sales import

![The same file uploaded twice: 0 new the second time](guide-images/19-sales.png)

**What you see.** Upload the day's sales file from the cash register (POS). Below are the recipes.

**What happens behind it.** One chicken burger uses 0.15 kg chicken, 1 bun, 0.02 L oil and so on. The code multiplies sales by recipes and takes the ingredients out of stock.

**Why does the second upload say 0 new?** Every sale has its own ID. The picture shows the same file uploaded twice: 128 new sales, then 0 new and 128 skipped. Stock changed only once.

**Files:** [sales/page.tsx](<../apps/web/src/app/(dashboard)/sales/page.tsx>) · [services/sales_import.py](../apps/api/app/services/sales_import.py)

---

### 4.13 Suppliers

![Suppliers with agreed and quoted prices](guide-images/20-suppliers.png)

**What you see.** Who sells what, the agreed price, and today's quoted price. When the quoted price is higher, a red badge shows how much. The manager can add a supplier or change an agreed price.

**File:** [suppliers/page.tsx](<../apps/web/src/app/(dashboard)/suppliers/page.tsx>)

---

### 4.14 Dish margins

![Beef tibs is above the 35% target](guide-images/21-margins.png)

**What you see.** What each dish costs to make, and what is left from the menu price. Red means the ingredients cost more than the owner's target, 35% of the price. Open a dish to see or change its recipe.

**Example:** the ingredients for Beef tibs cost ETB 277.18 and it sells for ETB 780. That is 35.5%, just above the target.

**"If quotes accepted"** shows what would happen if you accepted today's supplier prices.

**Files:** [margins/page.tsx](<../apps/web/src/app/(dashboard)/margins/page.tsx>) · [services/margins.py](../apps/api/app/services/margins.py)

---

### 4.15 Weekly report

![The last seven days in numbers](guide-images/22-report.png)

**What you see.** The last 7 days: money disputed and recovered, stock gaps, orders sent, how reliable each supplier is, and how much AI was used. It is emailed on Mondays with the 07:00 run. **Email it to me now** sends it at once.

**Files:** [report/page.tsx](<../apps/web/src/app/(dashboard)/report/page.tsx>) · [services/report.py](../apps/api/app/services/report.py)

---

### 4.16 Activity: the full history

There are three tabs. **What happened** lists every event and who did it:

![Every event, with who did it](guide-images/23-activity-feed.png)

**Agent runs** shows every step, with AI tokens and time. The morning planning used 0 tokens:

![The steps of the morning planning](guide-images/24-activity-run.png)

**Emails** shows every email exactly as the other person sees it:

![The summary email the manager receives](guide-images/25-activity-email.png)

**Review** in this email opens the order in the app. Opening it approves nothing.

**What does the email status "sending" mean?** The send was interrupted, and nobody can be sure whether Gmail sent it. The app does not try again by itself. The manager looks in Gmail's Sent folder and clicks *Yes, it was sent* or *No, it wasn't*.

**Files:** [activity/page.tsx](<../apps/web/src/app/(dashboard)/activity/page.tsx>) · [services/mailer.py](../apps/api/app/services/mailer.py) · [services/email_html.py](../apps/api/app/services/email_html.py)

---

### 4.17 Rules & settings

![Spending rules, suppliers, Google and permissions](guide-images/26-settings.png)

**What you see**
- **Spending rules:** the limits from section 4.6. Change one, and the next check uses the new number.
- **Cash available:** if money is short, the agent buys what runs out first and postpones the rest.
- **Approved suppliers:** an order to any other supplier always asks.
- **Google:** the account that sends the emails.
- **Permissions you gave:** every permission, who gave it, and whether it still works. **Revoke** stops one.

**File:** [settings-view.tsx](<../apps/web/src/app/(dashboard)/settings/settings-view.tsx>)

---

### 4.18 Search with Ctrl+K

![Searching for merk finds the supplier and its orders](guide-images/27-search.png)

Finds items, orders, suppliers, invoices and dishes. It can also start actions or ask the agent.

**File:** [command-palette.tsx](../apps/web/src/components/command-palette.tsx)

---

### 4.19 What kitchen staff see

![The kitchen staff menu is short](guide-images/28-staff-today.png)

Only Today, Orders and Stock. There is no decision list and no settings.

They can also just tell the agent what arrived:

![The agent turns one sentence into a full delivery record](guide-images/29-staff-delivery.png)

They wrote only about the tomatoes. The card shows **every** line, so a person can check it before Confirm.

If they ask for something only a manager can do, the agent says so:

![Kitchen staff ask to approve an order and the agent says only the manager can](guide-images/30-staff-refused.png)

**Hiding the menu is not the protection.** The backend checks the role on every request. The AI also gets a shorter list of tools for staff, without approvals.

---

### 4.20 On a phone

<img src="guide-images/31-phone.png" alt="The Today screen on a phone" width="300">

The main screens move to a bar at the bottom, so the kitchen can count and receive goods with a phone.

---

## 5. Follow one click through the code

This is the best way to understand the structure. **The manager presses "Confirm and send order #2".**

| # | What happens | Where |
|---|---|---|
| 1 | The button sends the choice "once" and the order's **version** | `decision-panel.tsx` → `order-detail.tsx` |
| 2 | The token is added and the request goes to the backend | `lib/api.ts` |
| 3 | The backend checks: signed in? a manager? this restaurant? | `core/auth.py`, `routes/orders.py` |
| 4 | It checks that the order did not change since the manager looked at it | `decide()` in `routes/orders.py` |
| 5 | It saves the permission | `grant()` in `services/policy.py` |
| 6 | It checks the rules again. The price rule fails, but the new permission allows it | `gate()` in `services/policy.py` |
| 7 | It writes the email and saves it | `try_send()` in `services/orders.py`, `draft()` in `services/mailer.py` |
| 8 | It saves "sending", **then** calls Gmail, then saves "sent" | `send()` in `services/mailer.py` |
| 9 | It marks the permission as used and accepts the new oil price | `orders.py`, `margins.py` |
| 10 | It writes to the history and adds the delivery day to the calendar | `common.py`, `google.py` |
| 11 | The screen shows the updated order | `order-detail.tsx` |

If you say "approve order 2 once" in the chat and press Confirm, `agent_actions.py` calls the same code from step 4. **There is no shortcut for the AI.**

---

## 6. Every file and its job

```
restaurant-purchasing-agent/
├── apps/
│   ├── api/        the backend (Python)
│   └── web/        the screens (TypeScript)
├── docs/           the documents
├── scripts/        setup and start commands
├── .github/        timers and automatic checks
└── render.yaml     how the backend is hosted
```

### 6.1 Backend: the entrance (`apps/api/app/`)

| File | Job |
|---|---|
| [main.py](../apps/api/app/main.py) | Starts the backend, connects all routes, gives every request an ID |
| [core/config.py](../apps/api/app/core/config.py) | Reads all settings and secret keys from the environment |
| [core/db.py](../apps/api/app/core/db.py) | Connects to the database |
| [core/auth.py](../apps/api/app/core/auth.py) | Passwords, tokens, and "is this person a manager?" |
| [core/security.py](../apps/api/app/core/security.py) | Checks the timer's secret key; signs the links in emails |
| [core/errors.py](../apps/api/app/core/errors.py) | Makes every error look the same |

### 6.2 Backend: the routes (`app/api/`)

A route receives a request, checks who is asking, and calls a service.

| File | Job |
|---|---|
| [routes/auth.py](../apps/api/app/api/routes/auth.py) | Sign in, and connecting Google |
| [routes/orders.py](../apps/api/app/api/routes/orders.py) | Orders, decisions, deliveries, invoices, credit requests |
| [routes/inventory.py](../apps/api/app/api/routes/inventory.py) | Items, stock, counts, sales, plan, menu, suppliers, search |
| [routes/control.py](../apps/api/app/api/routes/control.py) | Today screen, rules, permissions, chat, activity, emails, report |
| [routes/cron.py](../apps/api/app/api/routes/cron.py) | The two addresses the timers call |
| [routes/health.py](../apps/api/app/api/routes/health.py) | Says whether the server and database work |
| [agent_actions.py](../apps/api/app/api/agent_actions.py) | Runs a chat card after a person confirms it |
| [serialize.py](../apps/api/app/api/serialize.py) | Turns database rows into data for the screens |

### 6.3 Backend: the services (`app/services/`)

This is the heart of the platform.

| File | Job | Uses AI? |
|---|---|---|
| [forecast.py](../apps/api/app/services/forecast.py) | How much will we use, and how much to order | No |
| [external.py](../apps/api/app/services/external.py) | Gets holidays and rain | No |
| [budget.py](../apps/api/app/services/budget.py) | Chooses what to buy when cash is short | No |
| [policy.py](../apps/api/app/services/policy.py) | The rules and the permissions: may this order go? | No |
| [orders.py](../apps/api/app/services/orders.py) | Creates, sends, edits and receives orders | No |
| [runs.py](../apps/api/app/services/runs.py) | The 07:00 and 15:00 jobs | No |
| [ledger.py](../apps/api/app/services/ledger.py) | The list of stock changes | No |
| [counts.py](../apps/api/app/services/counts.py) | Counts, gaps, and what to count today | No |
| [sales_import.py](../apps/api/app/services/sales_import.py) | Reads the sales file and takes ingredients out of stock | No |
| [margins.py](../apps/api/app/services/margins.py) | What each dish costs | No |
| [report.py](../apps/api/app/services/report.py) | The weekly report | No |
| [mailer.py](../apps/api/app/services/mailer.py) | Saves and sends emails, and avoids sending one twice | No |
| [email_html.py](../apps/api/app/services/email_html.py) | The design of the emails | No |
| [google.py](../apps/api/app/services/google.py) | Talks to Gmail and Google Calendar | No |
| [common.py](../apps/api/app/services/common.py) | Rounding, today's date, writing the history | No |
| [invoices.py](../apps/api/app/services/invoices.py) | Checks an invoice | Reads the photo |
| [stockout.py](../apps/api/app/services/stockout.py) | Handles a supplier who can't deliver everything | Reads the message |
| [agent.py](../apps/api/app/services/agent.py) | The chat, its instructions and its tools | Yes |
| [actions.py](../apps/api/app/services/actions.py) | Checks what the AI proposes and makes the card | No |
| [gemini.py](../apps/api/app/services/gemini.py) | Calls Gemini, uses the backup model, counts tokens | Yes |

### 6.4 Backend: everything else (`apps/api/`)

| File or folder | Job |
|---|---|
| [app/models/](../apps/api/app/models/) | The database tables, listed in [section 7](#7-the-database) |
| [migrations/](../apps/api/migrations/versions/) | The history of database changes, applied in order |
| [scripts/seed.py](../apps/api/scripts/seed.py) | Creates the demo restaurant: 13 items, 5 dishes, 28 days of sales |
| [tests/test_business_rules.py](../apps/api/tests/test_business_rules.py) | Tests orders, rules, invoices, stock and emails |
| [tests/test_agent.py](../apps/api/tests/test_agent.py) | Tests the chat with a fake AI |
| [tests/test_health.py](../apps/api/tests/test_health.py) | Tests the health check and the timer's secret key |
| [tests/conftest.py](../apps/api/tests/conftest.py) | Test setup: a temporary database and fake emails |

### 6.5 Web app: the screens (`apps/web/src/app/`)

In Next.js, each folder with a `page.tsx` is one address. `(dashboard)` groups the signed-in screens; it is not part of the address. `[id]` means "any order" or "any invoice".

| File | Screen |
|---|---|
| `layout.tsx` | The frame of every page: font and title |
| `login/` | Sign in |
| `(dashboard)/layout.tsx` | The signed-in frame: menu, top bar, chat, search |
| `(dashboard)/page.tsx` | Today |
| `(dashboard)/plan/` | Purchasing plan |
| `(dashboard)/orders/` and `orders/[id]/` | Order list and one order |
| `(dashboard)/invoices/` and `invoices/[id]/` | Invoice list and one invoice |
| `(dashboard)/stock/` | Stock & counts |
| `(dashboard)/sales/` | Sales import |
| `(dashboard)/suppliers/` | Suppliers |
| `(dashboard)/margins/` | Dish margins |
| `(dashboard)/report/` | Weekly report |
| `(dashboard)/activity/` | Activity |
| `(dashboard)/settings/` | Rules & settings |
| `(dashboard)/approve/[token]/` | Where the email's Review button lands; it then opens the order |
| `error.tsx`, `global-error.tsx`, `not-found.tsx` | Friendly error pages |
| `globals.css` | Colours and base styles |

### 6.6 Web app: shared parts (`apps/web/src/`)

| File | Job |
|---|---|
| [components/chat-panel.tsx](../apps/web/src/components/chat-panel.tsx) | The agent chat and its cards |
| [components/decision-panel.tsx](../apps/web/src/components/decision-panel.tsx) | The five permission choices |
| [components/calculation.tsx](../apps/web/src/components/calculation.tsx) | The "how much to order" explanation |
| [components/supplier-update.tsx](../apps/web/src/components/supplier-update.tsx) | The supplier reply and its effect |
| [components/add-supplier.tsx](../apps/web/src/components/add-supplier.tsx) | The form for a new supplier |
| [components/command-palette.tsx](../apps/web/src/components/command-palette.tsx) | Ctrl+K search |
| [components/auth.tsx](../apps/web/src/components/auth.tsx) | Sends you to sign in if you are not signed in |
| [components/getting-started.tsx](../apps/web/src/components/getting-started.tsx) | The blue "How the agent works with you" box |
| [components/layout/](../apps/web/src/components/layout/) | Menu, top bar, page titles |
| [components/ui/](../apps/web/src/components/ui/) | Small reusable parts: buttons, tables, badges, messages |
| [lib/api.ts](../apps/web/src/lib/api.ts) | The only place that talks to the backend |
| [lib/use-api.ts](../apps/web/src/lib/use-api.ts) | Loads data, shows errors, refreshes the screens after a change |
| [lib/steps.ts](../apps/web/src/lib/steps.ts) | Turns `get_stock` into "Checked stock levels" |
| [lib/format.ts](../apps/web/src/lib/format.ts) | Writes money, amounts and dates |
| [lib/types.ts](../apps/web/src/lib/types.ts) | The shape of the data |
| [lib/events.ts](../apps/web/src/lib/events.ts) | Lets any button open the chat or the search |
| [lib/cn.ts](../apps/web/src/lib/cn.ts) | Joins style names |
| [e2e/main-flow.spec.ts](../apps/web/e2e/main-flow.spec.ts) | A test that uses the app in a real browser |

### 6.7 Automation (`.github/workflows/`)

| File | Job |
|---|---|
| [morning-check.yml](../.github/workflows/morning-check.yml) | Starts the planning; scheduled for 07:00 Ethiopian time |
| [delivery-followup.yml](../.github/workflows/delivery-followup.yml) | Starts the late-delivery check; scheduled for 15:00 |
| [keep-alive.yml](../.github/workflows/keep-alive.yml) | Wakes the free server so it doesn't sleep |
| [_call-cron.sh](../.github/workflows/_call-cron.sh) | Calls the backend, and tries up to 5 times |
| [ci.yml](../.github/workflows/ci.yml) | Runs the checks and tests on every change |

---

## 7. The database

25 tables, in groups:

| Group | Tables | What they keep |
|---|---|---|
| The restaurant | `restaurants`, `users` | The rules, and who can sign in |
| Buying | `suppliers`, `items`, `item_suppliers` | Who sells what, at which price |
| Stock | `stock_movements`, `stock_counts` | Every change, and every count |
| Selling | `menu_items`, `recipe_lines`, `sales_imports`, `sales` | Dishes, recipes, sales |
| Orders | `purchase_orders`, `po_lines`, `goods_receipts` | What was ordered, and what arrived |
| Bills | `invoices`, `invoice_lines`, `credit_requests` | What was billed, and money asked back |
| Permissions | `approval_grants`, `approval_links` | What the manager allowed, and the email links |
| Agent | `agent_conversations`, `agent_runs`, `agent_actions` | Chats, steps and cards |
| Records | `outbound_emails`, `activity_log`, `google_credentials` | Emails, history, the Google connection |

**How the same thing is stopped from happening twice**

| Thing | Protection |
|---|---|
| The scheduled planning running twice in a day | Each day has one key |
| The same sale twice | Every sale has an ID |
| The same email twice | One key per email, and "sending" is saved before Gmail is called |
| The same invoice twice | Its number is unique for each supplier |
| Using "allow once" twice | It is marked as used, and works for one version of the order |

---

## 8. Questions a new visitor asks

**The first page is slow. Is it broken?**
No. The free server sleeps when nobody uses it. Waking up takes about a minute.

**Are the emails real?**
Yes, on the live demo. They go to test inboxes, not to real suppliers. You can read all of them in Activity → Emails.

**I pressed "Run planning" twice. Why did the order number change?**
Every run by hand makes a new plan. It replaces the old orders nobody decided on, so you never decide the same thing twice. Orders already sent stay as they are, and count as "on the way".

**The plan says there is nothing to order.**
The stock covers the coming days, or the goods are already on the way.

**The plan looks too small.**
The forecast needs recent sales. If no sales file was uploaded for some days, those days count as zero. Upload the sales, or ask for the demo to be reset.

**Why can't I upload an invoice?**
Record the delivery first. The invoice is checked against what arrived.

**Does "Disputed" mean the money came back?**
No. It becomes "Recovered" only after the manager clicks *Supplier issued the credit*.

**Can the agent pay a supplier?**
No. The platform has no payment function.

**What does it not do yet?**
See **Known limits** in the [README](../README.md).

---

More: [20-minute test path](REVIEWER-GUIDE.md) · [Architecture](ARCHITECTURE.md) · [API routes](API.md) · [Run it yourself](SETUP.md)
