# Setup and hosting guide

Follow the steps in order. Every service here is on a free plan; **stop if any page asks for a credit card.**

| What | Where it ends up |
|---|---|
| Web app | `https://brain3.eyubirhanu.site` (Vercel) |
| Backend API | `https://api.brain3.eyubirhanu.site` (Render) |
| Database | Neon |
| Scheduled runs and keep-alive | GitHub Actions |

---

## 1. Run it locally

**Needs:** Node.js 24, Python 3.14, Git.

```powershell
# Backend (from apps/api)
py -3.14 -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
copy .env.example .env          # then fill in the values (step 2)
.venv\Scripts\alembic upgrade head
.venv\Scripts\python -m scripts.seed
.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

```powershell
# Web app (from apps/web)
npm install
copy .env.example .env.local
npm run dev
```

Open `http://localhost:3000` (web app) and `http://localhost:8000/docs` (API reference).
Without `DATABASE_URL` the backend uses a local SQLite file, which is enough to try things out.

**Checks before every commit**

```powershell
# apps/api
.venv\Scripts\ruff check . ; .venv\Scripts\ruff format --check . ; .venv\Scripts\pytest -q
# apps/web
npm run lint ; npx next typegen ; npx tsc --noEmit ; npm run build
```

## 2. Create the keys (you do this yourself)

Put each value in `apps/api/.env`. Never commit it.

1. **Gemini:** go to https://aistudio.google.com, choose **Get API key**, then **Create API key in new project**. Set `GEMINI_API_KEY`. The models are already set in `.env.example`: `gemini-3.5-flash-lite` for everyday work (500 requests a day free), `gemini-3.1-flash-lite` as a backup (another 500), and `gemini-3.6-flash` for hard decisions only (20 a day). Check **Rate Limit** in AI Studio if these change.
2. **Google Cloud (Gmail + Calendar):**
   1. Go to https://console.cloud.google.com and create a project called `restaurant-purchasing-agent`. **Don't enable billing.**
   2. Under **APIs & Services → Library**, enable **Gmail API** and **Google Calendar API**.
   3. Under **OAuth consent screen**, choose External and Testing, and add your own Gmail address as a test user.
   4. Under **Credentials → Create credentials → OAuth client ID → Web application**, add both redirect URIs:
      - `http://localhost:8000/v1/google/callback`
      - `https://api.brain3.eyubirhanu.site/v1/google/callback`
   5. Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`.
   6. In Testing mode, Google's sign-in tokens expire after 7 days. Reconnect from **Settings → Google** before the demo and again before submitting.
3. **Neon:** sign up at https://neon.com and create a project. Copy the connection string and change its start to `postgresql+psycopg://`. That's `DATABASE_URL`.
4. **Secrets:** run this twice, once for `CRON_SECRET` and once for `APPROVAL_LINK_SECRET`:
   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```
5. **Demo emails and logins:** set `DEMO_MANAGER_EMAIL` (the owner, who can also sign in with Google) and `DEMO_SUPPLIER_EMAIL` to addresses you control. Suppliers become `you+orders@…`, `you+produce@…` and so on. Set `DEMO_PASSWORD` for the demo logins `manager@demo-bistro.test` (manager) and `kitchen@demo-bistro.test` (staff). These are used only by the seed script.

## 3. Put the code on GitHub

Create a **new public** repository called `restaurant-purchasing-agent`. Public repositories get free GitHub Actions minutes. This folder is its own git repository: push it there, never the workspace around it.

```powershell
git remote add origin https://github.com/<your-username>/restaurant-purchasing-agent.git
git push -u origin main
```

## 4. Backend on Render

1. Sign up at https://render.com with GitHub.
2. Choose **New → Blueprint** and select the repository. Render reads `render.yaml`.
3. Fill in the secret values it asks for: the same values as your `.env`, using the Neon `DATABASE_URL`.
4. Wait for the deploy, then open `https://<service>.onrender.com/health`. You should see `{"status":"ok","database":"ok"}`.
5. Load the demo data from your machine against the production database: `python -m scripts.seed` (add `--reset` to wipe and reload the demo before recording or reviewing).

## 5. Web app on Vercel

1. Sign up at https://vercel.com with GitHub, choose **Add New → Project**, and select the repository.
2. Set **Root Directory** to `apps/web`.
3. Add the environment variable `NEXT_PUBLIC_API_URL=https://api.brain3.eyubirhanu.site`.
4. Deploy.

## 6. Domains

At the DNS provider for `eyubirhanu.site`:

| Name | Type | Value |
|---|---|---|
| `brain3` | CNAME | the value Vercel shows in **Project → Settings → Domains** after you add `brain3.eyubirhanu.site` |
| `api.brain3` | CNAME | the value Render shows in **Service → Settings → Custom Domains** after you add `api.brain3.eyubirhanu.site` |

Both platforms issue HTTPS certificates automatically once DNS resolves. That can take from a few minutes to an hour.

## 7. Scheduled runs and keep-alive (GitHub Actions)

In the repository, go to **Settings → Secrets and variables → Actions** and add:

| Secret | Value |
|---|---|
| `API_URL` | `https://api.brain3.eyubirhanu.site` |
| `WEB_URL` | `https://brain3.eyubirhanu.site` |
| `CRON_SECRET` | the same value as on Render |

| Workflow | When | What it does |
|---|---|---|
| `morning-check.yml` | 04:00 UTC (07:00 Addis Ababa) | Drafts orders and emails the summary |
| `delivery-followup.yml` | 12:00 UTC (15:00 Addis Ababa) | Reads replies and chases late deliveries |
| `keep-alive.yml` | every 5 minutes | Pings `/health` so the free server doesn't sleep while Brain³ reviews |
| `ci.yml` | every push | Lint, type-check, tests, build |

**Notes on scheduling**
- **Why every 5 minutes and not every minute:** 5 minutes is GitHub's shortest allowed schedule. Render sleeps after 15 minutes without traffic, so 5-minute pings keep it awake even when GitHub runs late.
- **Hours budget:** Render's 750 free hours a month are shared by every free service in the workspace, and running out suspends all of them until next month. One service kept awake all month uses about 744. So `keep-alive.yml` stays off until submission day: turn it on then (**Actions → Keep-alive → Enable workflow**), and off again after the review.
- **Retries:** scheduled runs retry for up to about 2.5 minutes while the server wakes, and are safe to run twice.
- **Test a run by hand:** in **Actions**, pick a workflow and choose **Run workflow**.

## 8. Final check before sending

- [ ] `https://api.brain3.eyubirhanu.site/health` returns `ok`
- [ ] `https://brain3.eyubirhanu.site` loads on desktop and phone
- [ ] A manual run of **Morning check** emails the summary
- [ ] The approve link opens the confirm page, and confirming sends the order email
- [ ] The Google connection was refreshed less than 7 days ago
- [ ] **Keep-alive** shows green runs in GitHub Actions
- [ ] No `.env` file is in the repository
