# Architecture — CloudTaskOps

This document explains how CloudTaskOps is put together and, more importantly,
why each part exists. It is written for a beginner who wants to understand the
project and explain it in a technical interview.

CloudTaskOps is a small task-management application with two front doors: a
server-rendered web interface and a JSON REST API. It is a teaching and
demonstration project, **not** a production system. The public Render service is
deliberately read-only; local development keeps full create, read, update and
delete (CRUD) behaviour.

## The one-sentence mental model

An HTTP request enters through the web or API blueprint, `TaskService` validates
the input, `TaskRepository` turns it into parameterised SQL, and SQLite stores
the result. Middleware wraps every request with access checks, timing, metrics,
structured logs and security headers.

If you remember only one sentence in an interview, use that one.

## System architecture

```mermaid
flowchart TB
    Client["Browser / REST API client"]

    subgraph Delivery["Delivery"]
        Proxy["Render HTTPS reverse proxy<br/>TLS termination"]
        Image["Docker image<br/>built locally in CI, never pushed"]
        Gunicorn["Gunicorn WSGI server<br/>1 worker, 4 threads"]
    end

    subgraph App["Flask application (create_app)"]
        Factory["Application factory<br/>ProxyFix, config, blueprints"]
        MW["Middleware<br/>demo mode, API key, CSRF<br/>timing, metrics, headers"]
        Web["Web blueprint<br/>server-rendered HTML"]
        API["API blueprint<br/>JSON REST"]
        Sys["System blueprint<br/>/health, /ready, /metrics"]
        Svc["TaskService<br/>validation and rules"]
        Repo["TaskRepository<br/>parameterised SQL"]
    end

    DB[("SQLite file<br/>instance/cloudtaskops.db<br/>one connection per request")]
    Prom["Prometheus server"]
    Graf["Grafana learning dashboard"]
    CI["GitHub Actions CI<br/>lint, tests, secrets, container"]

    Client -->|"HTTPS"| Proxy
    Proxy -->|"HTTP on app port"| Gunicorn
    Image -.->|"runs"| Gunicorn
    CI -.->|"builds and scans"| Image
    Gunicorn --> Factory
    Factory --> MW
    MW --> Web
    MW --> API
    MW --> Sys
    Web --> Svc
    API --> Svc
    Svc --> Repo
    Repo --> DB
    Sys -.->|"reads"| DB
    Sys -->|"Prometheus text format"| Prom
    Prom --> Graf
    Graf -.->|"human view"| Client
```

### Reading the diagram

- **Render terminates TLS** with a reverse proxy. Flask's `ProxyFix` trusts one
  set of `X-Forwarded-*` headers, so `request.is_secure` is correct behind that
  proxy. This is why the demo can set a `Secure` cookie flag on HTTPS and not on
  plain local HTTP.
- **Gunicorn is the WSGI server.** Flask's built-in server is for development
  only. The image uses one worker with four threads; the reason is explained in
  [ADR-002](adr/ADR-002-single-gunicorn-worker-metrics.md).
- **The application factory builds the app** through `create_app(overrides)`.
  Configuration comes from environment variables, with `overrides` used by tests
  so each test gets an isolated application and database.
- **Three blueprints split responsibilities**: `web` serves HTML forms, `api`
  serves JSON, and `system` serves `/health`, `/ready` and `/metrics`. Both
  `web` and `api` call the same `TaskService`, so there is one set of business
  rules rather than two.
- **SQLite is a local file**, reached through a connection stored on Flask's `g`
  object. The connection is created on first use and closed at teardown, so one
  request has one connection. See [ADR-001](adr/ADR-001-sqlite-vs-postgresql.md).
- **Prometheus and Grafana are a side branch.** They scrape `/metrics`; they do
  not sit in the request path. They are for practising observability, not for
  measuring real user traffic.
- **CI is another side branch.** It validates source and image and never
  deploys. See [CI.md](CI.md).

## Request flow

The sequence below shows a state-changing request in detail, including the three
checks in `before_request` and the work in `after_request`.

```mermaid
sequenceDiagram
    autonumber
    actor Client as Browser / API client
    participant Proxy as Render proxy
    participant Flask as Gunicorn + Flask
    participant MW as Middleware hooks
    participant Route as Web / API route
    participant Svc as TaskService
    participant Val as validation.py
    participant Repo as TaskRepository
    participant DB as SQLite via Flask g
    participant Err as Error handlers

    Client->>Proxy: HTTPS request
    Proxy->>Flask: HTTP request with X-Forwarded-* headers
    Flask->>MW: before_request
    MW->>MW: Start monotonic timer; ProxyFix marks request secure
    MW->>MW: Auto-detect Secure flag on session cookie

    alt DEMO_MODE is true and method is POST / PUT / PATCH / DELETE
        Note over MW,Err: Check runs before API-key and CSRF checks
        MW->>Err: Raise ForbiddenError (403)
        Err-->>Client: 403 JSON or HTML error, no route or DB access
    else Request is allowed to continue
        opt Path starts with /api and API_KEY is configured
            MW->>MW: Compare X-API-Key in constant time
            Note over MW: A mismatch raises ForbiddenError (403)
        end
        opt Browser form state change and CSRF_ENABLED
            MW->>MW: Compare session token with form / header token
            Note over MW: A mismatch raises ForbiddenError (403)
        end
        MW->>Route: Dispatch to web or API route
        Route->>Svc: Call a TaskService method
        Svc->>Val: validate_task_payload or validate_filters
        alt Input is invalid
            Val-->>Svc: ValidationError with field details
            Svc-->>Err: ValidationError
            Err-->>Client: 400 error response
        else Input is valid
            Val-->>Svc: Cleaned values
            Svc->>Repo: Call repository method
            Repo->>DB: Parameterised SQL through get_db()
            DB-->>Repo: Rows or row count
            Repo-->>Svc: Task objects
            Svc-->>Route: Task objects or statistics
            Route-->>Flask: HTML redirect with flash, or JSON 200 / 201
        end
    end

    Flask->>MW: after_request(response)
    MW->>MW: observe_request(): counters and latency histogram
    MW->>MW: Write structured JSON http_request log line
    MW->>MW: Add CSP, nosniff, DENY, Referrer-Policy, Permissions-Policy, COOP; HSTS on HTTPS
    MW-->>Flask: Response with security headers
    Flask-->>Proxy: HTTP response
    Proxy-->>Client: HTTPS response
    Note over Flask,DB: teardown_appcontext closes the request-scoped connection
```

`after_request` also runs for responses produced by error handlers, so a 403 or
400 response still gets metrics, a log line and security headers.

### Walkthrough in plain English

1. `before_request` starts a timer, fixes the secure-cookie decision, and then
   checks demo mode, the optional API key and CSRF, in that order. Demo mode is
   first so every state-changing route is blocked uniformly with a 403, before
   any key or token is even considered. Read-only demo mode is explained in
   [ADR-003](adr/ADR-003-read-only-demo-mode.md).
2. The route does no validation itself. It calls `TaskService`, which calls the
   validation helpers in `app/services/validation.py`. Invalid input raises a
   `ValidationError` with per-field details; the central error handlers turn it
   into a JSON 400 for API clients or a friendly HTML page for browsers.
3. `TaskRepository` is the only place that builds SQL. User values are bound as
   `?` parameters, column names for updates come from a fixed whitelist, and
   sort order comes from a fixed lookup table. That is what makes SQL injection
   unlikely here: user input never becomes SQL text.
4. `get_db()` lazily opens a connection on Flask's `g`; `close_db` is registered
   with `teardown_appcontext`, so it runs at the end of the request even on an
   error.
5. `after_request` records Prometheus counters and a latency histogram, writes
   one structured JSON log line, and adds the security headers. The browser
   form routes finish with a same-origin-safe redirect and a flash message;
   the API returns a consistent `{"success": true, "data": ...}` envelope.

## Layer responsibilities

| Layer | Main files | What it owns and why |
|-------|------------|----------------------|
| Configuration | `app/config.py` | One immutable `Config` dataclass loaded from environment variables. Keeps local, test and demo settings identical in shape. |
| Composition | `app/__init__.py` | `create_app(overrides)` wires `ProxyFix`, logging, errors, middleware, blueprints, database init and teardown in one place. |
| HTTP middleware | `app/middleware.py` | Access checks, timing, metrics, CSRF token creation and secure headers. Cross-cutting concerns live here, not in every route. |
| Errors | `app/errors.py` | Custom exception classes and one place that chooses JSON vs HTML error bodies. |
| Web UI | `app/web/routes.py`, `templates/`, `static/` | Server-rendered pages and forms. Works without JavaScript and keeps the browser attack surface small. |
| REST API | `app/api/routes.py` | JSON CRUD endpoints, statistics and a consistent response envelope. |
| Business logic | `app/services/task_service.py`, `app/services/validation.py` | Validation and orchestration. No SQL and no HTTP details, so rules are shared by both front doors. |
| Data model | `app/models/task.py` | `Task` dataclass and `TaskRepository`. The repository is the seam a future database change would pass through. |
| Persistence | `app/db/database.py` | Connections, schema, indexes, seeded demo rows and teardown. |
| Observability | `app/health.py`, `app/metrics.py`, `app/logging_config.py` | Probes, Prometheus metrics and one-JSON-object-per-line logs. |
| Tests | `tests/conftest.py`, `tests/` | Each test gets a temporary SQLite database through `create_app(overrides)`, so tests never touch real data. |
| CI | `.github/workflows/ci.yml` | Validates code and container; publishes nothing. See [CI.md](CI.md). |

## Key design decisions, and why

- **Layered rather than everything in a route.** A beginner can follow one path:
  route → service → repository → database. It also means validation is applied
  to both the web form and the JSON API because both call the same service.
- **No ORM.** The SQL is short and visible, which makes parameterised queries
  easy to see and audit. The trade-off is dialect-specific SQL, discussed in
  [ADR-001](adr/ADR-001-sqlite-vs-postgresql.md).
- **SQLite now, PostgreSQL later.** Zero setup matters more than horizontal
  scaling for a free single-replica demo. PostgreSQL is a documented future
  option for multi-user or multi-replica production; it is **not** implemented.
- **One Gunicorn worker with four threads.** In-process Prometheus counters are
  correct only when one process sees every request. Two workers once split the
  counters; see [ADR-002](adr/ADR-002-single-gunicorn-worker-metrics.md).
- **Read-only public demo.** With no user accounts, the safest simple control
  is to refuse all state-changing methods on the public deployment. It is a
  compensating control, not authentication; see
  [ADR-003](adr/ADR-003-read-only-demo-mode.md).
- **Security headers by default.** Strict CSP, `nosniff`, `DENY`,
  `Referrer-Policy`, `Permissions-Policy`, COOP and HSTS on secure requests are
  added centrally. Per-session CSRF tokens protect web forms, an optional
  `X-API-Key` protects `/api/*`, request bodies are capped at 1 MiB, API-key and
  token comparisons are constant-time, cookies are `HttpOnly` and `SameSite=Lax`
  with `Secure` auto-detected, and redirects only allow same-origin targets.
- **CI validates, never deploys.** See [CI.md](CI.md) and
  [DEPLOYMENT.md](DEPLOYMENT.md).

## Configuration and runtime

The same code runs locally, in Docker and on Render because settings come from
environment variables: `SECRET_KEY`, `DATABASE_PATH`, `FLASK_DEBUG`,
`FLASK_TESTING`, `LOG_LEVEL`, `MAX_CONTENT_LENGTH`, `CSRF_ENABLED`, `API_KEY`,
`DEMO_MODE`, `SEED_DEMO_DATA`, `METRICS_ENABLED`, `SECURE_HEADERS_ENABLED` and
the session-cookie flags. `tests/conftest.py` shows how `create_app(overrides)`
replaces them for a test.

The default `SECRET_KEY` is explicitly marked `dev-only-insecure-secret-change-me`
and the app logs a warning when it is used outside debug or test mode. The demo
data rows are labelled as demonstration data; they are not user data.

## What is implemented, what is a demo, what is future work

| Category | Item | Honest status |
|----------|------|---------------|
| Implemented | Application factory, three blueprints, layered task CRUD, validation, parameterised SQL, per-request connection, central errors | Coded and covered by tests |
| Implemented | Security headers, CSRF for web forms, optional API key, 1 MiB body cap, constant-time comparisons, safe redirect helper | Coded and covered by tests |
| Implemented | `/health`, `/ready`, `/metrics`, JSON logging, Prometheus counters/histogram/gauge | Coded; metrics are instance-local and reset on restart |
| Implemented | CI with lint, tests, coverage gate, secrets scan, container smoke test, Trivy gate and SBOM | Validating only; see [CI.md](CI.md) |
| Demonstration | Public Render deployment at <https://cloudtaskops.onrender.com> in read-only demo mode | Deployed for demonstration, not production |
| Demonstration | Minikube manifests and AWS/Terraform files | Prepared and validated locally; not a production deployment |
| Demonstration | Prometheus and Grafana stack | Local practice stack; no Alertmanager and no real traffic |
| Future work | PostgreSQL, real authentication and per-user data, horizontal scaling with multiprocess metrics | Documented only; **not implemented** |

## Verification snapshot

Locally verified on 2026-12-11: 91 tests pass, 94.6% branch coverage, Ruff is
clean, `pip-audit` is clean, Trivy reports 0 HIGH/CRITICAL findings, gitleaks
reports 0 leaks after a narrow exact-match allowlist for illustrative curl
commands in [`.gitleaks.toml`](../.gitleaks.toml), and Syft generates a CycloneDX
SBOM with 2799 components. Three earlier GitHub Actions runs
([48745450122](https://github.com/mandalbikash52012-oss/CloudTaskOps/actions/runs/48745450122),
[48745924036](https://github.com/mandalbikash52012-oss/CloudTaskOps/actions/runs/48745924036),
[48755275521](https://github.com/mandalbikash52012-oss/CloudTaskOps/actions/runs/48755275521))
all succeeded before this documentation upgrade.

Local verification was performed on macOS/arm64. Multi-architecture base-image
tags do **not** mean an amd64 build was built or tested here; no such local
verification was performed. Full detail is in the
[verification report](../FINAL_VERIFICATION_REPORT.md).

## If an interviewer asks you to walk through the project

Start with the mental model, then trace one request: "The browser or API client
sends a request. Render terminates TLS and Gunicorn hands it to Flask. Before
the route runs, middleware may reject a write in demo mode, check the API key or
check the CSRF token. The route calls the service, the service validates, and
the repository runs parameterised SQL against SQLite. On the way out, middleware
adds metrics, a JSON log line and security headers, and teardown closes the
connection." Then name the trade-off you understand: "SQLite keeps the demo
simple; PostgreSQL would be the next step. One Gunicorn worker keeps the
in-process metrics correct; scaling out needs multiprocess metrics."

## Public demo topology

```mermaid
flowchart LR
  Visitor --> Render[Render free web service]
  Render --> Gunicorn[1 worker / 4 threads]
  Gunicorn --> Guard[PUBLIC_DEMO guard: block mutations]
  Guard --> Viewer[Auto viewer session]
  Viewer --> Pages[Read-only dashboard and modules]
  Pages --> SQLite[(Ephemeral SQLite sample data)]
  Guard -. blocked .-> Admin[/admin, API docs, webhooks/]
```

The public demo uses the same Flask application with `PUBLIC_DEMO=true`, a
separate ephemeral SQLite file and clearly labelled sample data. It declares no
PostgreSQL, worker, Redis, Prometheus, Grafana, Loki or Mailpit service. See
`docs/PUBLIC_DEMO.md` for the exact proposed configuration and safety controls.

## Related documents

- [ADR-001: SQLite now, PostgreSQL later](adr/ADR-001-sqlite-vs-postgresql.md)
- [ADR-002: One Gunicorn worker and metrics](adr/ADR-002-single-gunicorn-worker-metrics.md)
- [ADR-003: Read-only demo mode](adr/ADR-003-read-only-demo-mode.md)
- [CI pipeline and action pinning](CI.md)
- [API reference](API.md) · [Monitoring](MONITORING.md) · [Deployment](DEPLOYMENT.md)
- [Troubleshooting](TROUBLESHOOTING.md) · [Security policy](../SECURITY.md)
