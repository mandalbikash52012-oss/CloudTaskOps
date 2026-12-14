# Platform monitoring, logs, email and API docs (local only)

This page covers the operational add-ons for the authenticated `platform_app`.
All admin endpoints are bound to `127.0.0.1`. Nothing here is a public service.

## 1. Prometheus metrics

`GET /platform/metrics` returns Prometheus text exposition format and needs **no
authentication** so Prometheus can scrape it. It is an **internal** endpoint:
keep it on loopback or a private network and never expose it through a public
reverse proxy. It is separate from `GET /platform/health`, which is unchanged.

Metric families (prefix `platform_`):

| Metric | Type | Labels | Purpose |
| --- | --- | --- | --- |
| `platform_http_requests_total` | Counter | `method`, `endpoint`, `status` | Request count |
| `platform_http_request_duration_seconds` | Histogram | `method`, `endpoint` | Request latency |
| `platform_http_errors_total` | Counter | `method`, `endpoint`, `status` | 4xx/5xx responses |
| `platform_uptime_seconds` | Gauge | – | Process uptime, refreshed at scrape time |
| `platform_job_failures_total` | Counter | `kind` | Jobs that exhausted retries |
| `platform_service_checks_total` | Counter | `result` | `ok` / `error` health checks |

Only Flask route names are used as label values — no query strings, headers,
form fields or request bodies. The scrape request itself is excluded from the
HTTP counters.

```bash
curl -s http://127.0.0.1:5001/platform/metrics | head
```

Each app instance uses its own `CollectorRegistry`, so no global state leaks
between processes or tests.

## 2. Structured JSON logs

`platform_app/logging_config.py` installs a stdout handler that emits exactly
one JSON object per line, e.g.

```json
{"timestamp":"2026-12-12T10:00:00.123Z","level":"INFO","logger":"platform_app","message":"email_sent","count":1}
```

Only an allowlist of structured fields is serialised. Headers (including
`Authorization` and `Cookie`), query strings, CSRF tokens, request bodies,
credentials and exception tracebacks are never logged. Exceptions are reduced
to their type name. Point your log shipper (Promtail/Loki) at stdout.

## 3. Email notifications (local Mailpit only)

`send_email(subject, body, recipients)` uses stdlib `smtplib` and reads
`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` and `SMTP_FROM` from the
app config. With `SMTP_HOST` unset it is a deliberate no-op and logs
`email_skipped`. Incident creation (owner) and task assignment (assignee) only
call it when the recipient's `NotificationPreference` allows email.

```bash
docker compose -f compose.platform-mailpit.yml up -d
SMTP_HOST=127.0.0.1 SMTP_PORT=1025 SMTP_FROM=platform@localhost \
  python serve_platform.py        # PORT=5001
curl -s http://127.0.0.1:8025/api/v1/messages
docker compose -f compose.platform-mailpit.yml down
```

Mailpit is bound to `127.0.0.1:1025`/`8025` only. No real external email is sent.
Current `axllent/mailpit:latest` serves its JSON API at `/api/v1/messages`
(`/api/v2/messages` returns 404); v1 was used for verification.

## 4. Swagger UI (admin only)

* `GET /api/v1/openapi.json` — parsed YAML from `docs/platform-openapi.yaml`.
* `GET /api/v1/docs` — Swagger UI using only vendored assets under
  `/static/swagger/` (`swagger-ui-dist 5.31.0`). No CDN at runtime, so CSP stays
  `script-src 'self'`.

Both require either an authenticated **platform admin** session or a valid API
token whose owner is a platform admin. Anonymous or non-admin requests get
`403`. Ordinary API routes keep their existing bearer-token rule.

## 5. Alerting rules and retention

`jobs.py` provides two hourly-deduplicated maintenance jobs:

* `incident_escalation` — open/investigating incidents older than
  `ESCALATION_MINUTES` (default 60) get severity raised one level
  (`SEV4 → SEV3 → SEV2 → SEV1`), an `IncidentEvent` and notifications.
* `retention_cleanup` — when `RETENTION_ENABLED` is true (default), deletes
  resolved incidents, check results and audit logs older than `RETENTION_DAYS`
  (default 90). Set `RETENTION_ENABLED=false` to disable destructive cleanup.

Configuration comes from environment variables or `PlatformConfig` overrides.

## 6. Monitoring stack

```bash
export GF_SECURITY_ADMIN_PASSWORD="$(python3 -c 'import secrets;print(secrets.token_hex(16))')"
docker compose -f compose.platform-monitoring.yml up -d
docker compose -f compose.platform-monitoring.yml down
```

Images are pinned and verified with `docker manifest inspect`:
`prom/prometheus:v3.5.0`, `grafana/grafana:12.2.0`, `grafana/loki:3.5.0`.
Prometheus scrapes `host.docker.internal:5001` and `:8001` at
`/platform/metrics`. Grafana provisions a Prometheus + Loki datasource and the
`CloudTaskOps Platform - HTTP, Errors & Jobs` dashboard. Grafana has **no**
default admin password: `GF_SECURITY_ADMIN_PASSWORD` is required (also supply
it when running `docker compose ... down`, because interpolation is validated
before the command runs). If the Grafana data volume was initialised with an
older password, reset it with
`docker exec <grafana-container> grafana-cli admin reset-admin-password <new>`.

Verified screenshots: `docs/screenshots-platform/monitoring-grafana.png` and
`monitoring-prometheus.png` (captured with the dashboard provisioned and all
Prometheus targets `UP`).

## Dependency note

`prometheus_client==0.26.0` is already in `requirements.txt`. Parsing the local
OpenAPI YAML uses PyYAML, now pinned as `PyYAML==6.0.4` in
`requirements-platform.txt`; the Docker image was rebuilt with it.

## Verification results (2026-12-13)

| Check | Command / evidence | Result |
|-------|--------------------|--------|
| Metrics endpoint | `curl /platform/metrics` | `platform_http_requests_total`, latency, uptime, job failures and service-check families present |
| Anonymous API docs | `curl /api/v1/docs`, `/api/v1/openapi.json` | HTTP 403 for both |
| Swagger assets | vendored under `/static/swagger/` | served locally, no CDN |
| Email no-op | `test_send_email_is_noop_without_smtp_host` | PASS |
| Email real local delivery | Mailpit compose + task assignment | 1 message in `GET /api/v1/messages`, to `assignee@example.com`, subject "Task assigned" |
| Prometheus targets | `/api/v1/targets` | `platform-compose`, `platform-dev`, `prometheus` all `up` |
| Loki readiness | `GET /ready` | HTTP 200 |
| Grafana health | `/api/health` | HTTP 200 |
| Dashboard provisioned | `/api/search?query=CloudTaskOps` | "CloudTaskOps Platform - HTTP, Errors & Jobs" present |
| Dashboard panels | Playwright element screenshot | 5 panels render; "No data" panels are honest (no job failures/service checks in window) |

Genuine screenshots: `docs/screenshots-platform/monitoring-prometheus.png`,
`monitoring-grafana.png` and `monitoring-panel-detail.png`.

A real fix was made during verification: the provisioned dashboard JSON initially
rendered panels without Grafana 12 `custom` field configuration; adding
`fieldConfig.defaults.custom` restored visible panels.
