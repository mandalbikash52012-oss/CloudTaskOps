# CloudTaskOps

**Cloud-Based Task Management and DevOps Monitoring Platform**

**Author:** Bikash Mandal · Final-year B.Tech CSE (AI & ML), SVCE(T)
**Version:** 1.0.0 · **License:** MIT

[![CI](https://github.com/mandalbikash52012-oss/CloudTaskOps/actions/workflows/ci.yml/badge.svg)](https://github.com/mandalbikash52012-oss/CloudTaskOps/actions/workflows/ci.yml)

**Live demo (read-only):** <https://cloudtaskops.onrender.com>
**GitHub:** <https://github.com/mandalbikash52012-oss/CloudTaskOps>

> A genuine, end-to-end portfolio project built to learn and demonstrate
> software engineering, cloud deployment, containers, CI/CD, monitoring,
> security and technical communication. Everything claimed here was actually
> observed: automated tests run locally, GitHub Actions completed successfully,
> and the live Render service was verified with real HTTP requests.

---

## Legend used throughout this document

| Marker | Meaning |
|--------|---------|
| ✅ **Implemented & verified** | Written and actually executed in this environment. |
| 🧪 **Optional demonstration** | Written and validated locally; not connected to paid or cloud services. |
| 🔮 **Future improvement** | Deliberately not implemented in version 1.0.0. |

---

## 1. Project overview

CloudTaskOps is a task manager with a professional SaaS-style dashboard and a
complete REST API. Around that working application sits a realistic DevOps
toolchain: unit and integration tests, linting, a production container, a CI
pipeline, health probes, Prometheus metrics, a Grafana dashboard, Kubernetes
manifests, a Terraform demonstration and a free-tier deployment blueprint.

The goal is not just to produce code. It is to give an interview candidate a
coherent system that can be **run, explained, broken, fixed and improved**.

## 2. Problem statement

Beginners often learn tools in isolation: a Flask tutorial here, a Docker
command there, a Terraform file somewhere else. In interviews they struggle to
explain how the pieces connect. This project solves that by putting one simple,
understandable application at the centre and layering real engineering practice
around it — without inventing professional experience or fake metrics.

## 3. Project objectives

1. Build a clean, modular Flask application with a real SQLite data layer.
2. Deliver a responsive, accessible dashboard with light and dark themes.
3. Expose a documented, validated REST API with health and metrics endpoints.
4. Apply software-engineering standards: typing, logging, error handling,
   pinned dependencies, linting and tests.
5. Containerise with a small, non-root, multi-stage image.
6. Automate quality checks with GitHub Actions and security scans.
7. Deploy on the Render free tier and verify the live service.
8. Provide optional Kubernetes, Terraform and monitoring demonstrations.
9. Document everything for a beginner, including interview preparation.

## 4. Key features

**Application** ✅

- Create, read, update and delete tasks.
- Mark tasks complete/incomplete, set priority and due date.
- Server-side search, filtering and five sort orders.
- Dashboard with four summary cards, progress bar and overdue indicators.
- Client-side instant search and a server-rendered fallback.
- Input validation, friendly flash messages and confirmation before deleting.
- Clearly labelled sample data; no real user information.
- **Read-only public demo mode:** `DEMO_MODE=true` blocks every state-changing
  web form and API call with HTTP 403, while local development keeps full CRUD.

**UI/UX** ✅

- Sidebar navigation, top bar and professional footer.
- Responsive desktop, tablet and mobile layouts.
- Dark/light theme persisted in the browser.
- Empty states, accessible forms, `aria-*` labels and visible focus rings.
- Consistent CSS variables, restrained palette and no unnecessary animation.

**API & operations** ✅

- REST endpoints with consistent JSON envelopes and meaningful status codes.
- `/health`, `/ready` and Prometheus `/metrics`.
- Structured JSON logs with request duration.
- OpenAPI 3.0 specification and curl examples.

## 5. Technology stack

| Area | Technology | Why |
|------|------------|-----|
| Language | Python 3.12+ (tested on 3.15.2) | Readable, widely used, works on Apple Silicon. |
| Web framework | Flask 3.1 | Small, explicit, good for learning WSGI. |
| Database | SQLite 3 (`sqlite3`) | Zero setup; parameterised queries visible in code. |
| Frontend | HTML5, CSS3, vanilla JavaScript | No build step; progressive enhancement. |
| Server | Gunicorn 27 | Production WSGI server with threads. |
| Testing | pytest 9, pytest-cov | Fast, isolated temporary databases. |
| Linting | Ruff 0.17 | Formatting and lint in one tool. |
| Security scan | pip-audit, Trivy | Dependency and image vulnerability scanning. |
| Metrics | prometheus-client 0.26 | Native Prometheus exposition format. |
| Containers | Docker, Docker Compose | Multi-stage, non-root, health check. |
| CI/CD | GitHub Actions | Least-privilege, no auto-deploy. |
| Cloud | Render free Docker web service | Configuration prepared, manual deploy. |
| Orchestration | Kubernetes / Minikube (optional) | Probes, security context, PVC. |
| IaC | Terraform + AWS provider (optional) | VPC/EC2 demonstration only. |
| Dashboards | Prometheus, Grafana (optional) | Local observability stack. |

## 6. Architecture

```mermaid
flowchart TB
    Client[Browser or API client] --> Proxy[Render reverse proxy / local port]
    Proxy --> Gunicorn[Gunicorn WSGI]
    Gunicorn --> Flask[Flask application factory]
    Flask --> Middleware[Middleware: metrics, headers, CSRF, API key]
    Middleware --> Web[Web blueprint]
    Middleware --> API[API blueprint]
    Middleware --> System[health / ready / metrics]
    Web --> Service[TaskService]
    API --> Service
    Service --> Repo[TaskRepository]
    Repo --> DB[(SQLite database)]
    System --> Prom[Prometheus]
    Prom --> Graf[Grafana]
```

Detailed layer diagram and request flow: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## 7. Project structure

```text
cloudtaskops/
├── app/
│   ├── __init__.py               # Application factory
│   ├── config.py                 # Environment-based configuration
│   ├── errors.py                 # Centralised error handlers
│   ├── health.py                 # /health, /ready, /metrics
│   ├── logging_config.py         # Structured JSON logging
│   ├── metrics.py                # Prometheus counters and histograms
│   ├── middleware.py             # Security headers, CSRF, API keys, timing
│   ├── api/routes.py             # REST API blueprint
│   ├── web/routes.py             # Server-rendered web routes
│   ├── db/database.py            # SQLite connection, schema, seed data
│   ├── models/task.py            # Task dataclass and repository
│   ├── services/
│   │   ├── task_service.py       # Business logic
│   │   └── validation.py         # Input validation
│   ├── templates/                # base.html, index.html, error.html
│   └── static/{css,js}/          # Dashboard styles and enhancement script
├── tests/                        # conftest + 6 test modules
├── k8s/                          # Namespace, ConfigMap, PVC, Deployment, Service
├── terraform/                    # Demonstration VPC/EC2 configuration
├── monitoring/                   # Prometheus, alerts, Grafana provisioning
├── docs/                         # ARCHITECTURE, API, DEPLOYMENT, etc.
├── .github/workflows/ci.yml      # CI pipeline
├── .github/ISSUE_TEMPLATE/       # Bug report and feature request
├── Dockerfile                    # Multi-stage, non-root image
├── docker-compose.yml            # Local app stack
├── render.yaml                   # Render Blueprint (manual deploy only)
├── requirements*.txt             # Pinned dependencies
├── pyproject.toml                # Ruff and pytest configuration
├── .env.example                  # Environment variable template
├── openapi spec → docs/openapi.yaml
└── README.md, SECURITY.md, CONTRIBUTING.md, CHANGELOG.md, LICENSE,
    INTERVIEW_GUIDE.md, RESUME_PROJECT.md, BEGINNER_GUIDE.md,
    IMPLEMENTATION_PLAN.md, FINAL_VERIFICATION_REPORT.md,
    MANUAL_STEPS_CHECKLIST.md, GIT_WORKFLOW.md
```

## 8. Quick start — local Python ✅

```bash
cd /Users/bikashmandal/cloudtaskops
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
python run.py
```

Open <http://127.0.0.1:5000/>. Health: <http://127.0.0.1:5000/health>.

## 9. Docker ✅

```bash
cp .env.example .env              # optional; adjust values
docker compose up -d --build
curl -s http://127.0.0.1:8000/health
docker compose logs -f app
docker compose down
```

The image is multi-stage, runs as `appuser` (non-root), exposes port 8000,
uses a health check and stores SQLite data in the named volume `task-data`.
It was built and tested on Apple Silicon (`linux/arm64`); the base images are
multi-arch so `linux/amd64` builds work too.

## 10. REST API ✅

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/tasks` | List with `q`, `status`, `priority`, `sort` |
| GET | `/api/tasks/{id}` | Get one task |
| POST | `/api/tasks` | Create (201 + `Location`) |
| PUT | `/api/tasks/{id}` | Partial update |
| DELETE | `/api/tasks/{id}` | Delete |
| GET | `/api/stats` | Dashboard statistics |
| GET | `/health` | Liveness + database check |
| GET | `/ready` | Readiness |
| GET | `/metrics` | Prometheus metrics |

```bash
curl -s http://127.0.0.1:8000/api/tasks | python3 -m json.tool
curl -X POST http://127.0.0.1:8000/api/tasks \
  -H 'Content-Type: application/json' \
  -d '{"title":"Prepare interview demo","priority":"high"}'
```

Full reference: [`docs/API.md`](docs/API.md). Machine-readable spec:
[`docs/openapi.yaml`](docs/openapi.yaml).

## 11. CI/CD pipeline ✅

`.github/workflows/ci.yml` runs on pull requests and pushes to `main`:

1. Checkout (`actions/checkout@v4`) and Python setup (`actions/setup-python@v5`).
2. Install pinned dependencies.
3. `ruff format --check` and `ruff check`.
4. Unit + integration tests with pytest and an 80% coverage gate.
5. Upload the coverage report as an artifact.
6. `pip-audit` dependency scan.
7. Docker image build using Buildx/BuildKit (local load only).
8. Container smoke test: `/health`, `/ready`, `/api/stats`, non-root user.
9. Trivy scan for HIGH/CRITICAL vulnerabilities.

Permissions are `contents: read`. **No publish, deploy or credential use is
configured.** A manual deployment would need explicit authorisation and
encrypted secrets.

**Verified on GitHub:** runs `48745450122` (`95037df`), `48745924036`
(`f23b185`) and later runs all completed with conclusion `success` — both Python
3.12 and 3.13 lint/test jobs and the Docker build, smoke test and Trivy scan job
passed. A first run (`48743462559`) failed only at Trivy because of vulnerable
Debian base packages and a stale pip SBOM; both were fixed in the image. Actions
are pinned to current maintained majors.

## 12. Kubernetes 🧪

```bash
minikube start --driver=docker
docker build -t cloudtaskops:local . && minikube image load cloudtaskops:local
kubectl apply -k k8s/
kubectl get all -n cloudtaskops
kubectl port-forward -n cloudtaskops svc/cloudtaskops 8080:80
kubectl delete -k k8s/
```

Includes namespace, ConfigMap, optional Secret template, PVC, one-replica
Deployment with probes/resources/security context, and a ClusterIP Service.
`kubectl kustomize k8s/` was validated locally. See
[`docs/KUBERNETES.md`](docs/KUBERNETES.md).

## 13. Terraform 🧪

```bash
cd terraform
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

Describes a VPC, public subnet, internet gateway, restricted security group and
one EC2 instance. `fmt` and `validate` passed locally. **No `plan` with AWS
credentials, `apply` or `destroy` was run.** See
[`docs/TERRAFORM.md`](docs/TERRAFORM.md).

## 14. Monitoring 🧪

```bash
docker compose -f monitoring/docker-compose.monitoring.yml up -d
# Prometheus :9090 · Grafana :3000 (demo login admin/admin)
```

Prometheus config and four alert rules passed `promtool check`. The stack was
started locally: both scrape targets were `up`, the sum of
`cloudtaskops_http_requests_total` was queryable, all four alert rules loaded,
and the dashboard was auto-provisioned in Grafana. See
[`docs/MONITORING.md`](docs/MONITORING.md).

## 15. Security implementation ✅

- Parameterised SQL everywhere and a whitelist for updatable columns.
- Server-side validation with field-level structured errors.
- Jinja autoescaping, strict CSP and no `innerHTML` for untrusted text.
- Per-session CSRF tokens on browser forms; JSON requirement + optional API key
  for API mutations.
- Secure response headers, HSTS on HTTPS, 1 MiB request limit.
- Read-only public demo: `DEMO_MODE=true` rejects all mutation methods with 403
  before API-key/CSRF checks; mutation controls are hidden in the UI.
- No hardcoded credentials; secrets come from environment variables.
- Non-root container, multi-stage build, pinned and audited dependencies.

Details and honest limitations: [`SECURITY.md`](SECURITY.md).

## 16. Automated test results ✅

Executed locally on **2026-12-11**, Python **3.15.2**, macOS `darwin arm64`:

```text
87 passed in 0.53s
TOTAL coverage: 94.4% (statements 550, missed 23)
```

Covered: startup, dashboard rendering, health/readiness/metrics, full CRUD
through the API and web forms, validation failures, missing resources, SQL
injection attempts, XSS escaping, CSRF, API keys, request-size limits, database
schema/repository/statistics, error handling, and **read-only demo enforcement
on every mutation route**. See
[`FINAL_VERIFICATION_REPORT.md`](FINAL_VERIFICATION_REPORT.md) for the full
breakdown. The CI workflow repeats the same checks on Python 3.12 and 3.13 and
has completed successfully on GitHub.

## 17. Cloud deployment ✅

**Live service:** <https://cloudtaskops.onrender.com> — a free Render Docker web
service connected to the GitHub repository. `render.yaml` uses a generated
secret, `healthCheckPath: /health` and `autoDeployTrigger: "off"`, so deploys
are manual.

Verified live on 2026-12-11 with real HTTP requests:

| Endpoint | Result |
|----------|--------|
| `GET /` | HTTP 200, dashboard HTML with branding and sample tasks |
| `GET /health` | HTTP 200 `{"status":"healthy","checks":{"database":"ok"}}` |
| `GET /ready` | HTTP 200 `{"status":"ready"}` |
| `GET /api/stats` | HTTP 200, 6 tasks, 33.3% completion rate |
| `GET /api/tasks` | HTTP 200, 6 sample tasks |
| `GET /metrics` | HTTP 200 Prometheus text |
| Security headers | CSP, HSTS, `nosniff`, `DENY`, `Referrer-Policy` present |

The public service runs with `DEMO_MODE=true`, so it is **read-only**: all POST,
PUT, PATCH and DELETE requests return HTTP 403 with a structured JSON error.
Local development uses `DEMO_MODE=false` and keeps full CRUD.

Official free-tier limits are documented in [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md):
15-minute idle spin-down, 750 free instance hours/month, ephemeral filesystem
and SQLite data loss on restart, and a possible future PostgreSQL migration.
No payment information was entered and no paid resources were created.

## 18. Known limitations

- The public demo has no user authentication; `DEMO_MODE=true` makes it
  read-only, but a writable deployment would need real access control.
- SQLite is single-file and unsuitable for multi-replica or durable production
  storage; free-tier restarts reset data.
- No rate limiting, no audit trail and no per-user ownership.
- Prometheus counters are per-process; one Gunicorn worker is used so the demo
  is consistent. Multi-worker setups need `PROMETHEUS_MULTIPROC_DIR`.
- Free-tier spin-down means the first request after idle can take about a minute.

## 19. Future improvements 🔮

- PostgreSQL data layer behind the existing repository interface.
- Authentication, per-user tasks and role-based access control.
- Rate limiting and audit logging.
- Alembic migrations and a formal OpenAPI-generated client.
- Multiple Gunicorn workers with multiprocess metrics.
- Optional automated deployment behind a manually approved workflow.

## 20. Screenshots and live demo

Actual screenshots captured from the running application with headless Chrome:

| View | Image |
|------|-------|
| Dashboard — light theme (1440 px) | ![Light dashboard](docs/screenshots/dashboard-light.png) |
| Dashboard — dark theme (1440 px) | ![Dark dashboard](docs/screenshots/dashboard-dark.png) |
| Narrow viewport (500 px) | ![Narrow dashboard](docs/screenshots/dashboard-narrow.png) |
| Read-only public demo (1440 px) | ![Read-only dashboard](docs/screenshots/dashboard-readonly.png) |

> Headless Chrome enforces a minimum window width of 500 px, so the narrow
> image shows the responsive layout at that width rather than at 390 px.

- **Live demo URL (verified):** <https://cloudtaskops.onrender.com> — read-only
  demonstration mode. For full CRUD, follow the local installation steps.

## 21. Learning and interview material

- [`BEGINNER_GUIDE.md`](BEGINNER_GUIDE.md) — every file, technology and command
  explained simply, with exercises.
- [`INTERVIEW_GUIDE.md`](INTERVIEW_GUIDE.md) — 50 questions and answers, intro
  scripts, HR questions, troubleshooting scenarios, KubeNine preparation and
  AI-generated-code questions.
- [`RESUME_PROJECT.md`](RESUME_PROJECT.md) — ATS-friendly resume content.
- [`GIT_WORKFLOW.md`](GIT_WORKFLOW.md) — suggested honest commits per phase.
- [`CONTRIBUTING.md`](CONTRIBUTING.md), [`SECURITY.md`](SECURITY.md),
  [`CHANGELOG.md`](CHANGELOG.md), [`LICENSE`](LICENSE).

---

**Bikash Mandal** — built as a learning portfolio project, December 2026.
