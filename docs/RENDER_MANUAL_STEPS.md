# Render manual deployment steps — v2 public read-only showcase

**Status:** BLOCKED in this environment. Render CLI is not installed and
`RENDER_API_KEY` is not set, so the live service cannot be changed
programmatically without exposing or requesting credentials. The following
exact settings can be completed by you in the Render dashboard.

## Preserved live state (before change)

- URL: <https://cloudtaskops.onrender.com>
- `/health` returned HTTP 200 with `database: ok` on 2026-12-14 05:25 UTC.
- `POST /api/tasks` returned HTTP 403 (read-only v1 demo).
- Secure headers present: CSP, HSTS, `nosniff`, `DENY`, `Referrer-Policy`.
- Screenshot: `docs/screenshots/live-v1-before-v2.png`.
- Source configuration: `render.yaml`.

## Change the existing service (keeps the same URL)

1. Open <https://dashboard.render.com> and select the service named
   **`cloudtaskops`**.
2. **Settings → Build & Deploy**
   - Runtime / Language: **Docker**
   - Dockerfile path: `./Dockerfile.platform`
   - Start command:
     ```
     sh -c "python platform_cli.py seed-public-demo && exec gunicorn --bind 0.0.0.0:${PORT:-10000} --workers 1 --threads 4 --timeout 60 --access-logfile - --error-logfile - wsgi_demo:app"
     ```
   - Health check path: `/platform/health`
   - Branch: `main`
   - Auto deploy: **Off**
   - Plan: **Free** (do not upgrade)
3. **Environment** — set exactly:
   | Key | Value |
   |---|---|
   | `PLATFORM_SECRET_KEY` | Generate: `python3 -c "import secrets; print(secrets.token_hex(32))"` |
   | `PUBLIC_DEMO` | `true` |
   | `REGISTRATION_ENABLED` | `false` |
   | `DATABASE_URL` | `sqlite:////app/instance/public-demo.db` |
   | `SESSION_COOKIE_SECURE` | `true` |
   | `WORKER_ENABLED` | `false` |
   | `LOG_LEVEL` | `INFO` |
   Remove any `API_KEY`, `GITHUB_WEBHOOK_SECRET`, `SMTP_*` or `DEMO_MODE`
   variables that are not needed by the public showcase.
4. **No additional resources**: do not add PostgreSQL, Redis, persistent disk,
   background worker, cron job or custom domain. Keep total cost **$0**.
5. Trigger **Manual Deploy → Deploy latest commit**. Do not push to main again
   to deploy (auto deploy is off).
6. Wait for the deploy to become **Live**.

## Post-deploy verification

```bash
curl -i https://cloudtaskops.onrender.com/platform/health
curl -s -o /dev/null -w '%{http_code}\n' https://cloudtaskops.onrender.com/
curl -s -o /dev/null -w '%{http_code}\n' https://cloudtaskops.onrender.com/register   # 403
curl -s -o /dev/null -w '%{http_code}\n' https://cloudtaskops.onrender.com/admin     # 403
curl -s -o /dev/null -w '%{http_code}\n' -X POST https://cloudtaskops.onrender.com/api/v1/tasks -H 'Content-Type: application/json' -d '{}'  # 403
```

Then open the site and check the 15 public pages, light/dark theme and mobile
layout. Genuine page screenshots can be captured from the live URL.

## Rollback

In Render, open **Deploys**, choose the last v1 deploy and click **Rollback**,
or reapply `render.yaml` from the dashboard. There is no attached database
volume for the public demo, so no data migration is required. See
`docs/DEPLOYMENT_ROLLBACK_PLAN.md`.
