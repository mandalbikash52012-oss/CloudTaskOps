# CloudTaskOps

A working task manager with a production-inspired engineering toolchain: a
Flask application, SQLite data layer, REST API, automated tests, a non-root
container, GitHub Actions quality gates, Prometheus metrics, a free-tier cloud
demonstration, and local Kubernetes/Terraform/monitoring examples.

**[Project showcase — view everything](https://mandalbikash52012-oss.github.io/CloudTaskOps/)** ·
[Live demo (read-only)](https://cloudtaskops.onrender.com) ·
[Source code](https://github.com/mandalbikash52012-oss/CloudTaskOps) ·
[Documentation](docs/ARCHITECTURE.md)

[![CI](https://github.com/mandalbikash52012-oss/CloudTaskOps/actions/workflows/ci.yml/badge.svg)](https://github.com/mandalbikash52012-oss/CloudTaskOps/actions/workflows/ci.yml)
[![Release](https://img.shields.io/badge/release-v2.0.0-blue)](https://github.com/mandalbikash52012-oss/CloudTaskOps/releases/tag/v2.0.0)
[![Live demo](https://img.shields.io/badge/live-read--only%20v1-orange)](https://cloudtaskops.onrender.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-blue)
![Flask](https://img.shields.io/badge/Flask-3.1-blue)
![Docker](https://img.shields.io/badge/Docker-multi--stage-blue)
![Prometheus](https://img.shields.io/badge/Prometheus-metrics-orange)

> **Status:** `v2.0.0` is merged to `main` with green CI and ready for zero-cost deployment (`render.demo.yaml`); the live public URL currently serves read-only `v1`.

| Feature | v1 (Live Read-Only Demo) | v2.0.0 Platform (Ready for Deploy) |
| :--- | :--- | :--- |
| **Database** | SQLite (`sqlite3`) | PostgreSQL |
| **Auth & Roles** | None (read-only public demo) | Users, workspaces, authenticated sessions |
| **Core Features** | Task CRUD, filters, stats | Projects, Kanban tasks, incidents, SSRF-safe service monitoring, background jobs |
| **API & Docs** | REST API + JSON envelopes | Versioned REST API + OpenAPI/Swagger |
| **Observability** | Prometheus + Grafana | Prometheus, Grafana, Loki + local Mailpit email |
| **Automated Tests** | 91 unit/API tests | 79 unit/API tests + 6 Playwright E2E tests |

![CloudTaskOps public read-only demo — overview dashboard](docs/screenshots/public-demo/overview.png)
*Public read-only demo — overview dashboard with genuine database-derived metrics.*

![CloudTaskOps public read-only demo — Kanban task board](docs/screenshots/public-demo/board.png)
*Public read-only demo — Kanban task board with clearly labelled sample tasks.*

**Verified locally:** 91 v1 tests, 79 v2 tests, 6 Playwright E2E tests (176 total); Ruff,
pip-audit, Gitleaks and Trivy clean. Staged local load: 10/25/50 users, 0
errors. See the [final verification report](FINAL_VERIFICATION_REPORT.md).

### Run the v2 demo

```bash
sh scripts/start-demo.sh          # opens http://127.0.0.1:8001
sh scripts/stop-demo.sh
sh scripts/status.sh              # Git, endpoints, containers, public links
```

See [`docs/DEMO_GUIDE.md`](docs/DEMO_GUIDE.md) for the five-minute walkthrough,
[`docs/SCREENSHOTS.md`](docs/SCREENSHOTS.md) for genuine images and
[`docs/ZERO_COST_LAUNCH.md`](docs/ZERO_COST_LAUNCH.md) for the deployment
recommendation.

A **zero-cost public v2 showcase** is prepared in [`render.demo.yaml`](render.demo.yaml)
and [`docs/PUBLIC_DEMO.md`](docs/PUBLIC_DEMO.md). It is read-only, has no
registration, no managed database, no worker and no exposed admin interfaces,
and was tested locally under a 512 MB limit. Screenshots:
[`docs/screenshots/public-demo/`](docs/screenshots/public-demo/). Release notes:
[`RELEASE_NOTES_v2.0.0.md`](RELEASE_NOTES_v2.0.0.md),
[`docs/PLATFORM.md`](docs/PLATFORM.md) and
[`PLATFORM_VERIFICATION.md`](PLATFORM_VERIFICATION.md). Safe merge instructions:
[`docs/MERGE_PLAN.md`](docs/MERGE_PLAN.md); exact Render dashboard steps:
[`docs/RENDER_MANUAL_STEPS.md`](docs/RENDER_MANUAL_STEPS.md), with the pre-change
backup in [`docs/DEPLOYMENT_BACKUP.md`](docs/DEPLOYMENT_BACKUP.md).

## Quick start

```bash
git clone https://github.com/mandalbikash52012-oss/CloudTaskOps.git && cd CloudTaskOps
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
python run.py
```

Open <http://127.0.0.1:5000/>. Health: <http://127.0.0.1:5000/health>.

The local server binds to `127.0.0.1` and keeps full create/edit/delete
functionality. The public demo runs with `DEMO_MODE=true` and rejects every
mutation with HTTP 403.

---

## Key features

- **Application:** task CRUD, completion, priority, due dates, server-side
  search/filter/sort, dashboard statistics, browser themes and an empty state.
- **API:** consistent JSON envelopes, field-level validation errors, `POST`
  returns `201` with a `Location` header, plus `/health`, `/ready` and `/metrics`.
- **Engineering:** application factory, immutable config, service and repository
  layers, type hints, structured JSON logs, centralised error handling.
- **Security:** parameterised SQL, strict CSP, secure headers, per-session CSRF
  tokens, optional API key, 1 MiB request limit, secure session cookies and a
  read-only public demo mode.
- **Applied GenAI (v2.0.0):** optional Gemini incident triage with a deterministic offline demo fallback (no API key required).
- **Delivery:** multi-stage non-root image, GitHub Actions quality gates,
  Prometheus/Grafana dashboard, Minikube manifests, Terraform demonstration and
  a Render Blueprint with manual deployment.

Full details: [API reference](docs/API.md) ·
[OpenAPI specification](docs/openapi.yaml) · [Security](docs/SECURITY.md).

## Architecture

```mermaid
flowchart LR
  U[Browser / API client] --> P[Local port 8001 or Render]
  P --> G[Gunicorn: 1 worker, 4 threads]
  G --> F{Application}
  F --> V1[v1 demo: Flask + SQLite + read-only guard]
  F --> V2[v2 platform: Flask-Login + SQLAlchemy]
  V2 --> W[Web modules and OpenAPI API]
  W --> SVC[Services, jobs, monitoring checks]
  SVC --> PG[(PostgreSQL)]
  V2 -. public demo .-> PD[SQLite sample data, read-only guard]
  W --> M[Prometheus metrics + JSON logs]
  M --> PR[Prometheus / Loki]
  PR --> GR[Grafana]
  CI[GitHub Actions] -. validates .-> G
```

The request lifecycle, data model and decision records are in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/adr/](docs/adr/).

## Technology stack

| Area | Choice | Reason |
|------|--------|--------|
| Language | Python 3.12+ | Readable, typed, runs on Apple Silicon and Linux. |
| Web | Flask 3.1, Gunicorn 27 | Explicit WSGI application, one worker with threads. |
| Data | SQLite via `sqlite3` | Zero setup and visible parameterised queries. |
| Frontend | HTML, CSS, vanilla JS | No frontend build step. |
| Quality | pytest, pytest-cov, Ruff, pip-audit | Fast isolated tests and static checks. |
| Security | Gitleaks, Trivy, Syft | Secret, vulnerability and SBOM evidence. |
| Containers | Docker, Docker Compose | Multi-stage, non-root, health check. |
| Observability | Prometheus, Grafana | Application metrics and a provisioned dashboard. |
| Demonstrations | Minikube/Kubernetes, Terraform | Validated locally; no managed cluster or AWS resources. |
| Cloud | Render free Docker service | Manual deployment, generated secret, read-only demo. |

## Local development

```bash
python -m pytest -q --cov=app --cov-report=term-missing
ruff format --check app tests run.py wsgi.py
ruff check app tests run.py wsgi.py
python -m pip_audit -r requirements.txt
```

Tests use a temporary SQLite database per test; they never touch the real
data file. Local CRUD is enabled; set `DEMO_MODE=true` to exercise the same
read-only restrictions as the public service.

## Docker deployment

```bash
cp .env.example .env                  # optional; adjust values
docker compose up -d --build
curl -s http://127.0.0.1:8000/health
docker compose logs -f app
docker compose down
```

Host ports are bound to `127.0.0.1`; the container still listens on
`0.0.0.0:8000` so the Render deployment works unchanged. The image uses a
non-root user, a Python-based health check and a named volume for SQLite.
Only `linux/arm64` was built and tested here.

## CI pipeline

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) validates every pull
request and push to `main`:

1. checkout, install pinned dependencies (Python 3.12 and 3.13 matrix);
2. Ruff format check and Ruff lint;
3. pytest with a 90% coverage gate and JUnit report;
4. pip-audit dependency scan;
5. Gitleaks secret scan;
6. Docker image build, container smoke test, Trivy HIGH/CRITICAL gate;
7. CycloneDX SBOM generation and artifact upload.

Actions are pinned to full commit SHAs, permissions are `contents: read`, and
concurrency cancels duplicate runs. The workflow **does not publish or deploy
anything**. See [docs/CI.md](docs/CI.md) and the
[verified GitHub runs](https://github.com/mandalbikash52012-oss/CloudTaskOps/actions).

## Infrastructure demonstrations

| Demonstration | Status | Guide |
|---------------|--------|-------|
| Minikube / Kubernetes | Deployed locally, readiness and pod recovery verified | [docs/KUBERNETES.md](docs/KUBERNETES.md) |
| Terraform AWS VPC/EC2 | `fmt` and `validate` passed; nothing applied | [docs/TERRAFORM.md](docs/TERRAFORM.md) |
| Prometheus + Grafana | Config and rules validated; dashboard provisioned | [docs/MONITORING.md](docs/MONITORING.md) |
| Render Blueprint | Live free service verified, manual deploy only | [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) |

These are demonstrations of engineering practice, not managed production
infrastructure and not deployed AWS resources.

## Monitoring

`GET /metrics` exposes request counts, latency histograms, error counts,
uptime and default process metrics with bounded labels. Prometheus scrapes the
local app and Grafana serves a provisioned dashboard; both admin interfaces
bind to loopback and Grafana requires a locally generated password.

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(24))"
cp monitoring/.env.example monitoring/.env   # set the generated password
docker compose -f monitoring/docker-compose.monitoring.yml up -d
```

Proposed (not historically measured) objectives are in [docs/SLO.md](docs/SLO.md).

## Security

Implemented controls and their limits are documented in
[SECURITY.md](SECURITY.md) and [docs/SECURITY.md](docs/SECURITY.md). A scan
passing does not prove that software is vulnerability-free: it shows no known
issues of the selected severities at scan time. The public demo is read-only
because it has no authentication, not because it is hardened for multi-user
use.

## Known limitations

- **v1 demo only:** no authentication, rate limiting, audit trail or per-user ownership; these are implemented in v2.0.0.
- SQLite is single-file; free-tier restarts reset data and multiple replicas
  would need PostgreSQL.
- Prometheus counters are in-process, so the image uses one Gunicorn worker.
- `linux/amd64` was not built or tested on this Apple Silicon machine.
- CI validates code only; deployment and release require explicit approval.

## Author

<p align="center">
  <img src="docs/images/bikash-mandal.jpg" alt="Photo of Bikash Mandal" width="160">
</p>

**Bikash Mandal** — self-directed learning portfolio, December 2026.
[GitHub](https://github.com/mandalbikash52012-oss/CloudTaskOps) ·
[Live demo](https://cloudtaskops.onrender.com) ·
[Interview guide](INTERVIEW_GUIDE.md) ·
[Résumé project content](RESUME_PROJECT.md) ·
[Engineering audit](ENGINEERING_AUDIT.md) ·
[Release notes](RELEASE_NOTES.md)
