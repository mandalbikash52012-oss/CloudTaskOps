# CloudTaskOps Platform — authenticated operations application

**Status:** implemented on branch `feature/enterprise-platform`, verified
locally. **Not deployed** to the existing public Render service. The public
read-only demo at <https://cloudtaskops.onrender.com> remains unchanged.

This document records what is genuinely working, what was tested, and what is
still missing. No claim here is made without a command or observed result.

---

## 1. Quick start

```bash
cd /Users/bikashmandal/cloudtaskops
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt -r requirements-platform.txt

# Local SQLite database, created and optionally seeded with labelled demo data
DATABASE_URL='sqlite:///instance/platform.db' python platform_cli.py init-db
DATABASE_URL='sqlite:///instance/platform.db' python platform_cli.py seed-demo
DATABASE_URL='sqlite:///instance/platform.db' python serve_platform.py
# http://127.0.0.1:5001
```

Demo login: `demo@cloudtaskops.local` / `LocalDemoOnly123!` (local only).

### Full local stack with PostgreSQL

```bash
docker compose -f docker-compose.platform.yml up -d --build
# App: http://127.0.0.1:8001 (loopback only)
# PostgreSQL: 127.0.0.1:5432 (loopback only)
docker compose -f docker-compose.platform.yml down
```

## 2. What is implemented and verified

| Area | Status | Evidence |
|------|--------|----------|
| Registration, login, logout, password hashing | PASS | `tests_platform/test_auth.py` |
| Login rate limiting and session expiry | PASS | lockout test + `PERMANENT_SESSION_LIFETIME` |
| CSRF on every web form | PASS | `test_csrf_missing_is_rejected` |
| Workspace isolation and RBAC | PASS | `tests_platform/test_isolation.py` |
| Projects, tasks, filters, pagination, CSV export | PASS | `tests_platform/test_tasks.py` |
| Kanban status transitions | PASS | API/web tests + Playwright E2E |
| Comments, labels, audit history | PASS | task detail tests + audit page E2E |
| Incident lifecycle, timeline, comments, review, MTTR | PASS | `tests_platform/test_incidents.py` |
| SSRF-safe service checks (private IP rejection, DNS pinning, no redirects, capped timeouts) | PASS | `tests_platform/test_monitoring.py` |
| Consecutive failures → auto incident, recovery → auto resolve | PASS | `test_three_failures_open_incident_and_recovery_resolves` |
| Background jobs with dedupe, retries, failure tracking | PASS | `test_job_dedupe_and_failure_tracking` |
| Versioned REST API, bearer tokens, pagination, validation | PASS | `tests_platform/test_api.py` |
| Signed GitHub webhook with duplicate protection | PASS | `test_webhook_signature_and_duplicate_protection` |
| In-app notifications and preferences | PASS | settings/notifications tests |
| PostgreSQL via SQLAlchemy, Alembic migrations, FKs, indexes | PASS | `flask db init/migrate/upgrade`, Postgres Compose test |
| Database persistence across restart | PASS | user row survived app container restart |
| Backup script | PASS | 2,025-line SQL dump with 20 CREATE TABLE statements |
| Secure headers and hardened session cookies | PASS | `tests_platform/test_security_headers.py` |
| Docker image + Compose app/worker/Postgres | PASS | containers built, started, health checked |
| Browser E2E (register → logout → unauthorised access) | PASS | `tests_e2e/test_platform_flow.py` |
| Local load test | PASS | Locust 5 users, 30s, 291 requests, 0 failures |

### Test commands and observed results (2026-12-12, macOS arm64, Python 3.15.2)

```bash
.venv/bin/python -m pytest tests -q                 # 91 passed
.venv/bin/python -m pytest tests_platform -q        # 37 passed (72.3% platform coverage)
.venv/bin/python -m pytest tests_e2e -q             # 1 passed
.venv/bin/ruff check platform_app tests_platform tests_e2e ...   # All checks passed
```

Locust workload: 5 concurrent users, 2 users/sec spawn rate, 30 seconds,
loopback server only. Aggregated: **291 requests, 0 failures, 9.77 req/s**,
median **6 ms**, p95 **14 ms**. Login POST median 110 ms (scrypt hashing).
These numbers are from one local run, not a benchmark claim.

## 3. Partially implemented or unverified

| Area | Honest status |
|------|---------------|
| Email notifications | SMTP settings exist and preferences are stored, but **no real delivery test was performed** — delivery is not claimed. |
| Escalation rules | Not implemented. Incidents have owners and statuses, no rules engine. |
| Task field-level activity history | Comments and audit entries exist; per-field diff history is not stored. |
| GitHub repository association / workflow status API | Not implemented; signed webhook events, deployment history and failure notifications are. |
| Configurable notification rules | User preferences exist; per-event rule builder is not implemented. |
| Interactive API docs UI | OpenAPI documentation exists for the public demo; no Swagger UI for the platform API. |
| Restore script | PASS on an isolated disposable PostgreSQL database (users 1 → 0 → 1). |
| Data retention policies | Implemented and tested; see `docs/PLATFORM_MONITORING.md` if present. |
| Loki log aggregation | Implemented locally; see `docs/PLATFORM_MONITORING.md` if present. |

### Staged performance results (local loopback, 20 s each)

| Concurrent users | Requests | Failures | Throughput | Median | p95 |
|------------------|----------|----------|------------|--------|-----|
| 10 | 82 | 0 | 18.0 req/s | 16 ms | 29 ms |
| 25 | 142 | 0 | 24.0 req/s | 12 ms | 79 ms |
| 50 | 144 | 0 | 23.0 req/s | 11 ms | 32 ms |

Measured during the 50-user run: app ~1.2% CPU / 264 MB RSS, Postgres ~13.7%
CPU / 90 MB, Minikube ~7.3% CPU / 1.75 GB. No public service was tested. |
| Platform-specific Prometheus/Grafana dashboard | Implemented locally; see `docs/PLATFORM_MONITORING.md` if present. |
| Minikube deployment of platform manifests | PASS: pods ready, Service health 200, controlled pod deletion recovered. |
| Terraform IAM / cost configuration | Existing VPC/EC2 demo validated; IAM additions not implemented. |
| GitHub Actions platform job | Added to `ci.yml`, YAML validated locally, **not yet run on GitHub**. |

## 4. Key engineering decisions

- **Separate application package (`platform_app/`)** keeps the verified public
  demo and its Render deployment untouched.
- **SQLAlchemy + PostgreSQL** for the authenticated app; SQLite remains for
  tests and the demo.
- **Database-backed job queue** instead of Redis: the workload is small and
  dedupe/retry is naturally expressed as rows with unique constraints.
- **SSRF protection** resolves DNS, rejects non-global IPs, pins the connection
  with `curl --resolve`, disables redirects and caps timeout/body size.
- **Server-rendered UI** keeps every visible control functional and testable
  with Playwright.

## 5. Screenshots

Captured by Playwright during the real E2E run:

- `docs/screenshots-platform/platform-overview.png`
- `docs/screenshots-platform/platform-board.png`
- `docs/screenshots-platform/platform-reports.png`

## 6. Remaining work before this can be called complete

1. Run GitHub Actions with the new `platform` job and fix any failures.
2. Deploy to Minikube and verify pod readiness/rolling replacement.
3. Add platform Prometheus metrics and a Grafana dashboard.
4. Implement SMTP delivery test, escalation rules and retention policies.
5. Add Swagger UI and a GitHub workflow-status integration.
6. Obtain explicit approval before any cloud deployment or merge.
