# Zero-cost public v2 showcase — proposed configuration

**Status:** prepared and tested locally. **Not deployed.** The existing live
site still serves the original read-only v1 application.

## Files

- `render.demo.yaml` — proposed free Render web service definition.
- `wsgi_demo.py` — WSGI entry point that forces `PUBLIC_DEMO=true`, SQLite and
  no worker.
- `platform_cli.py seed-public-demo` — creates clearly labelled sample data in
  a separate workspace without touching existing data.

## How it stays free and safe

| Control | Implementation |
|---------|----------------|
| Plan | Render `free` (0.1 CPU / 512 MB). Local test used 512 MB limit: ~82 MB RSS. |
| Database | Ephemeral SQLite file at `/app/instance/public-demo.db`, reseeded on cold start. No managed Postgres. |
| Worker | Disabled (`WORKER_ENABLED=false`). No background jobs or scheduled checks. |
| Registration | `REGISTRATION_ENABLED=false`; GET `/register` returns 403. |
| Mutations | Server-side guard rejects POST/PUT/PATCH/DELETE with JSON 403 `read_only`. |
| Admin | `/admin`, `/settings` POST, `/api/v1/docs`, `/api/v1/openapi.json` and webhook blocked. |
| Monitoring targets | One fixed sample service pointing at the project's own public health URL; no arbitrary target creation. |
| Admin interfaces | No PostgreSQL, Prometheus, Grafana, Loki or Mailpit services are declared or exposed. |
| Data | Separate `Public Demo — Sample Data` workspace; captured response times are labelled as local measurements, not simulated uptime. |
| HTTPS cookies | `SESSION_COOKIE_SECURE=true` on Render; auto viewer session gives read-only dashboard access. |

## Exact proposed change to the existing Render service

Blueprint `render.demo.yaml` targets the existing service name `cloudtaskops`,
preserving <https://cloudtaskops.onrender.com>. Applying it would replace the
v1 service. This requires explicit approval and is a deliberate manual action;
`autoDeployTrigger` remains `off`.

Manual dashboard equivalent if a blueprint apply is undesirable:

1. Runtime: **Docker**, Dockerfile path `./Dockerfile.platform`.
2. Build/start command:
   `sh -c "python platform_cli.py seed-public-demo && exec gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 60 --access-logfile - --error-logfile - wsgi_demo:app"`
3. Health check path: `/platform/health`.
4. Environment: `PLATFORM_SECRET_KEY` (generated), `PUBLIC_DEMO=true`,
   `REGISTRATION_ENABLED=false`, `DATABASE_URL=sqlite:////app/instance/public-demo.db`,
   `SESSION_COOKIE_SECURE=true`, `WORKER_ENABLED=false`, `LOG_LEVEL=INFO`.
5. Plan: Free. No Postgres service, disk, worker or additional resources.

## Local verification

```bash
docker build -f Dockerfile.platform -t cloudtaskops-demo:test .
docker run -d --name ct-demo-test -p 8002:8000 --memory=512m --cpus=0.5 \
  -e PLATFORM_SECRET_KEY=local-test \
  -e PUBLIC_DEMO=true -e REGISTRATION_ENABLED=false \
  -e SESSION_COOKIE_SECURE=false \
  -e DATABASE_URL=sqlite:////app/instance/public-demo.db \
  cloudtaskops-demo:test sh -c \
  "python platform_cli.py seed-public-demo && exec gunicorn --bind 0.0.0.0:8000 --workers 1 --threads 4 --timeout 60 wsgi_demo:app"
```

Observed: health 200, all 15 public pages 200, mutations 403, registration 403,
admin 403, API docs 403, webhook 403, ~82 MB memory under 512 MB cap, no browser
console errors. Screenshots: `docs/screenshots/public-demo/`.

## Rollback

Redeploy the previous v1 build from Render's deploy history, or reapply the
original `render.yaml`. No database volume is attached to the public demo, so
rollback does not require data migration. See
`docs/DEPLOYMENT_ROLLBACK_PLAN.md`.
