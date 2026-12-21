# Testing — CloudTaskOps v2.0.0

All commands run from the repository root with `.venv` activated.

## Automated suites

| Suite | Command | Latest result |
|-------|---------|---------------|
| v1 application | `.venv/bin/python -m pytest tests -q` | 91 passed |
| v2 platform | `.venv/bin/python -m pytest tests_platform -q` | 58 passed |
| PostgreSQL integration | `DATABASE_URL=postgresql+psycopg://cloudtaskops:localdevpassword@localhost:5432/cloudtaskops .venv/bin/python -m pytest tests_platform -q` | 58 passed |
| Playwright E2E | `.venv/bin/python -m pytest tests_e2e -q` | 6 passed (screenshots go to a temp dir, not the repo) |
| v2 health/readiness | `.venv/bin/python -m pytest tests_platform/test_health.py -q` | 3 passed |
| Lint | `.venv/bin/ruff check app tests platform_app tests_platform tests_e2e` | All checks passed |
| Format | `.venv/bin/ruff format --check app tests platform_app tests_platform tests_e2e` | All formatted |
| Dependency audit | `.venv/bin/python -m pip_audit -r requirements.txt -r requirements-platform.txt` | No known vulnerabilities |
| Secret scan | Gitleaks with `.gitleaks.toml` | No leaks |
| Container scan | Trivy on both images | 0 HIGH/CRITICAL |

## What the browser tests cover

- Registration, invalid credentials, logout and unauthorised access prevention.
- Project and task CRUD, assignment, Kanban transitions and edits.
- Incident creation and status updates.
- Service creation and real check history.
- Navigation, reports, deployments, automation, audit, team, notifications,
  settings, admin permission boundary, light/dark theme persistence, mobile
  layout, form validation and browser console errors.

## Performance procedure

Local stack only. Never point Locust at the public Render site.

```bash
.venv/bin/locust -f tests_performance/locustfile.py --headless \
  -u 10 -r 5 -t 20s --host http://127.0.0.1:8001
```

Repeat with `-u 25` and `-u 50`. Record throughput, median, p95, error rate and
`docker stats --no-stream`. Actual results are in `FINAL_VERIFICATION_REPORT.md`.

## Manual checks performed

- Worker health after container rebuild (healthy, logs show DB wait/retry).
- PostgreSQL persistence across app restart.
- Backup and restore into an isolated disposable database.
- Signed webhook: 202 valid, 200 duplicate, 401 invalid signature.
- Loki retention from `/config`; Grafana dashboard panels from Playwright.
- Health endpoints: v1 `/health` live 200; v2 `/platform/health` and
  `/platform/ready` 200; Docker app/worker/postgres `healthy`; Kubernetes
  readiness `/platform/ready` and liveness `/platform/health` verified.
- Reliability fix: PostgreSQL Compose service now uses `restart: unless-stopped`
  so a Docker daemon interruption does not leave the app crash-looping.
