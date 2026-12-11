# Free cloud deployment on Render

> **Status:** Deployment configuration is prepared. **No live deployment was
> performed while creating this project, and no live URL is claimed.** All
> steps below are manual actions for you to complete in your own Render account.

Documentation checked against official Render sources on **2026-12-11**:

- <https://render.com/docs/free>
- <https://render.com/docs/docker>
- <https://render.com/docs/blueprint-spec>
- <https://render.com/docs/web-services>

Always re-check those pages before deploying: free-tier terms can change.

---

## 1. What will be deployed

The repository contains a `Dockerfile` that Render builds with BuildKit. The
image runs Gunicorn with two worker processes and reads the port from the
`PORT` environment variable (Render sets it; the default is **10000**). The
health check path is `/health`.

`render.yaml` defines one **free** Docker web service in the `oregon` region
with generated `SECRET_KEY` and `autoDeployTrigger: "off"`, so pushes do **not**
trigger deploys automatically. You trigger each deploy manually from the
dashboard.

---

## 2. Create the account and connect GitHub

1. Go to <https://dashboard.render.com/register> and sign up using GitHub.
2. Authorise Render to access your GitHub account. You can limit access to the
   single `cloudtaskops` repository.
3. Push your project to a GitHub repository first (see `GIT_WORKFLOW.md`).
   A local folder alone cannot be deployed.

---

## 3. Option A — deploy using the Blueprint (recommended)

1. In the Render Dashboard click **New → Blueprint**.
2. Connect the GitHub repository containing `render.yaml`.
3. Render reads the file and shows one service named `cloudtaskops`.
4. When prompted for `API_KEY`, either enter a random value or leave it blank
   for local demonstration purposes. Never reuse a real password.
5. Click **Apply** to create and build the service. This is a manual action you
   authorise — do not do it automatically from CI.

## Option B — create the service manually

1. Click **New → Web Service** and select your GitHub repository.
2. Set:
   - **Name:** `cloudtaskops`
   - **Region:** Oregon (or your nearest)
   - **Branch:** `main`
   - **Language / Runtime:** `Docker`
   - **Dockerfile Path:** `./Dockerfile`
   - **Compute plan:** `Free`
   - **Health Check Path:** `/health`
3. Under **Environment**, add:
   - `SECRET_KEY` — generate a long random value:
     `python3 -c "import secrets; print(secrets.token_hex(32))"`
   - `DATABASE_PATH` = `instance/cloudtaskops.db`
   - `LOG_LEVEL` = `INFO`
   - `DEMO_MODE` = `true`
   - `SEED_DEMO_DATA` = `true`
   - `CSRF_ENABLED` = `true`
   - `METRICS_ENABLED` = `true`
   - `SECURE_HEADERS_ENABLED` = `true`
   - `FLASK_DEBUG` = `false`
   - `API_KEY` — optional; set a random token if you want `/api/*` protected
4. Click **Deploy Web Service**.

---

## 4. Verify the deployment

Once the deploy status is **Live**:

1. Copy the `onrender.com` URL from the dashboard.
2. Visit `<your-url>/` — you should see the CloudTaskOps dashboard with sample
   tasks and the "Demonstration mode" note.
3. Check `<your-url>/health` → `{"status":"healthy", ...}`
4. Check `<your-url>/ready` → `{"status":"ready", ...}`
5. Check `<your-url>/api/stats` → JSON statistics. If `API_KEY` was set, add the
   header: `curl -H "X-API-Key: YOUR_KEY" https://<your-url>/api/stats`
6. Check `<your-url>/metrics` → Prometheus text output.

Record the real URL only after you have personally verified these responses.

---

## 5. Inspect deployment logs

1. Open the service in the Render Dashboard.
2. Select the **Logs** tab (or a specific deploy → **Deploy Log**).
3. Look for JSON lines such as `application_initialized` and `http_request`.
4. Build failures appear in the **Deploy Log**; runtime failures in **Logs**.

---

## 6. Troubleshooting common deployment failures

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| Build fails at `pip install` | Bad pin or unsupported wheel | Check `requirements.txt`; compare local `pip install -r requirements.txt`. |
| Deploy fails with "no port detected" | Server bound to wrong port | Confirm Gunicorn uses `${PORT}` (our Dockerfile does). Do not use 18012, 18013 or 19099. |
| Health check failing | `/health` returns 503 or times out | Check logs for database errors; confirm `DATABASE_PATH` directory is writable. |
| 403 on every API call | `API_KEY` is set and header missing | Send `X-API-Key`, or remove the `API_KEY` environment variable for a public demo. |
| CSRF 403 on forms | Session secret changed between instances | Keep a stable `SECRET_KEY`; do not regenerate it on every deploy. |
| App appears offline then loads | Free service was spun down | Wait about a minute; the first request wakes it. |
| Data reset after restart | Ephemeral filesystem / spin-down | Expected. See section 7. |

---

## 7. Free-tier limitations (official, as of 2026-12-11)

- **Spins down after 15 minutes without inbound traffic.** The next request
  wakes it in about one minute and Render shows a loading page meanwhile.
- **750 free instance hours per workspace per month.** Spun-down services do
  not consume hours. If hours run out, all free services are suspended until
  the next month.
- **Monthly included outbound bandwidth and build pipeline minutes** apply.
  Exceeding them may cause charges if a payment method exists, or suspension
  of free services if it does not.
- **Ephemeral filesystem.** Local files, including a SQLite database, are
  lost on every redeploy, restart or spin-down. Free services cannot attach a
  persistent disk.
- **One instance only.** No scaling, no one-off jobs and no shell access on the
  free plan.
- Reserved ports `18012`, `18013` and `19099` cannot be used.
- Render may **restart a free service at any time**.
- Free Postgres databases are limited to 1 GB, expire 30 days after creation,
  and have no backups — so they are not a permanent fix either.

### Why SQLite loses data here

SQLite stores the whole database in a file. Render's free web service has an
ephemeral container filesystem: when the instance is replaced or spun down,
that file disappears. On the next start, `init_db()` creates a fresh database
and re-seeds the sample tasks. This is acceptable for a demonstration but not
for real user data.

### Future production path: PostgreSQL

A production version would:

1. Use a managed Postgres database (for example Render Postgres on a paid plan
   or another provider's free tier).
2. Add a database driver (`psycopg[binary]`) and replace `TaskRepository`'s
   `sqlite3` queries with an equivalent Postgres implementation behind the same
   repository interface.
3. Read a `DATABASE_URL` environment variable instead of `DATABASE_PATH`.
4. Run schema migrations explicitly instead of `CREATE TABLE IF NOT EXISTS`.
5. Then scale to multiple Gunicorn workers/instances safely.

This is a **future improvement**, not something implemented in version 1.0.0.

---

## 8. While the service is spun down

`/robots.txt` receives an automatic "disallow all" response from Render and
does not wake the service. Other paths wake it normally.

---

## 9. What is deliberately not done

- No payment information was entered.
- No paid resources were created.
- No automatic deploy was configured (`autoDeployTrigger: "off"`).
- No live URL is claimed in this repository until you verify one yourself.
