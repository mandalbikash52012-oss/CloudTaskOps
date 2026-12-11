# Architecture — CloudTaskOps

## System overview

```mermaid
flowchart TB
    U[Browser / API client] -->|HTTP| R[Render reverse proxy :443]
    R -->|HTTP :10000| G[Gunicorn WSGI server]
    G --> F[Flask application factory]

    subgraph APP["Flask application"]
        M[Middleware<br/>metrics + security headers<br/>CSRF + API key]
        W[Web blueprint<br/>HTML + forms]
        A[API blueprint<br/>JSON REST]
        H[System endpoints<br/>/health /ready /metrics]
        S[TaskService<br/>validation + business rules]
        D[TaskRepository<br/>parameterised SQL]
        E[Error handlers<br/>JSON / HTML]
    end

    F --> M
    M --> W
    M --> A
    M --> H
    W --> S
    A --> S
    S --> D
    D --> DB[(SQLite<br/>instance/cloudtaskops.db)]
    W -.errors.-> E
    A -.errors.-> E

    A -->|Prometheus client library| MET[/metrics endpoint/]
    MET --> P[Prometheus]
    P --> GRAF[Grafana dashboard]
```

## Request flow (example: create a task)

1. Browser submits `POST /tasks` with a CSRF token, or an API client sends
   `POST /api/tasks` with JSON and an optional `X-API-Key`.
2. `before_request` starts a timer and enforces CSRF or API-key access control.
3. The route calls `TaskService.create_task(payload)`.
4. `validate_task_payload()` checks type, length, priority, date and boolean
   fields. Invalid input raises `ValidationError`.
5. `TaskRepository.create()` builds an `INSERT` with `?` placeholders and
   commits through the request-scoped SQLite connection.
6. The route redirects with a flash message (web) or returns HTTP 201 with the
   new task and a `Location` header (API).
7. `after_request` records Prometheus counters/histograms, writes a structured
   JSON log line and adds secure response headers.
8. `teardown_appcontext` closes the database connection.

## Layer responsibilities

| Layer | Files | Responsibility |
|-------|-------|----------------|
| Configuration | `app/config.py` | Read environment variables; provide one immutable config object. |
| Composition | `app/__init__.py` | Application factory; wire blueprints, logging, errors, DB and proxy handling. |
| HTTP middleware | `app/middleware.py`, `app/errors.py` | Timing, metrics, secure headers, CSRF, API keys, consistent errors. |
| Web UI | `app/web/routes.py`, `templates/`, `static/` | Server-rendered dashboard with progressive JS enhancement. |
| REST API | `app/api/routes.py` | JSON CRUD endpoints and statistics. |
| Observability | `app/health.py`, `app/metrics.py`, `app/logging_config.py` | Probes, Prometheus metrics and JSON logs. |
| Business logic | `app/services/` | Validation and orchestration; no SQL and no HTTP. |
| Data model | `app/models/task.py` | `Task` dataclass and `TaskRepository` with parameterised SQL. |
| Persistence | `app/db/database.py` | Connections, schema, seed data, teardown. |

## Design decisions

- **Why SQLite?** Zero setup, standard library, ideal for a single-replica
  demonstration. It keeps the learner focused on application and DevOps
  concepts. See `docs/DEPLOYMENT.md` for its limitations.
- **Why `sqlite3` instead of an ORM?** The SQL is visible and short, which makes
  parameterised queries easy to understand and audit.
- **Why server-rendered forms?** The UI works without JavaScript, CSRF is
  straightforward, and error messages are simple flash notifications. The REST
  API is still complete and independently testable.
- **Why one replica in Kubernetes?** `ReadWriteOnce` PVC + a local SQLite file
  cannot be shared. Horizontal scaling would require a networked database.
- **Why Gunicorn?** Flask's built-in server is for development only. Gunicorn is
  a production WSGI server with multiple workers and graceful restarts.
- **Why multi-stage Docker?** The runtime image contains only the virtualenv
  and source code — no pip cache, no build tooling, smaller attack surface.

## Deployment targets

| Target | Status | Notes |
|--------|--------|-------|
| Local Python | Implemented and verified | `python run.py` on port 5000. |
| Docker / Compose | Implemented and verified | Port 8000, persistent volume, non-root user. |
| Render free web service | Deployed and verified | <https://cloudtaskops.onrender.com>, read-only demo mode. |
| Minikube | Optional demonstration | One replica, PVC, probes, security context. |
| AWS via Terraform | Demonstration only | Never applied in this project. |
