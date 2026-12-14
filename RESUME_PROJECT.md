# Resume project content — CloudTaskOps

Use only the verified content below. Replace the links only if they change. Do
not add numbers, user counts, ratings or outcomes that were not actually
measured. Every result on this page was observed on 2026-12-11; see
[`FINAL_VERIFICATION_REPORT.md`](FINAL_VERIFICATION_REPORT.md) and
[`ENGINEERING_AUDIT.md`](ENGINEERING_AUDIT.md) for the supporting commands.

---

## Professional project title

**CloudTaskOps — Cloud-Native Task Manager with CI/CD, Containers and Monitoring**

## Short project summary

A self-directed portfolio project: a modular Flask task manager with a REST
API and SQLite database, packaged as a non-root Docker image, validated by an
automated test suite and a three-job GitHub Actions pipeline, and demonstrated
with real Kubernetes, Prometheus/Grafana and free-tier cloud deployments.

## ATS-friendly project bullets

- Built a modular Flask task manager with CRUD, search/filter/sort, server-side
  validation, structured JSON errors, a responsive light/dark dashboard and a
  REST API with `/health`, `/ready` and Prometheus `/metrics` endpoints.
- Designed a layered data path (routes → TaskService → TaskRepository → SQLite)
  using parameterised SQL, a column whitelist and isolated test databases;
  verified 91 automated tests with 94.6% branch coverage on Python 3.15.2.
- Containerised the app in a multi-stage, non-root Docker image with a Python
  health check and loopback-only Compose bindings; built and smoke-tested it on
  `linux/arm64` only.
- Implemented CI/CD with three GitHub Actions jobs (lint/test matrix 3.12/3.13,
  gitleaks secret scan, container build + smoke test + Trivy + CycloneDX SBOM),
  actions pinned to full SHAs, `contents: read` permission, a 90% coverage gate
  and retained reports; Ruff, pip-audit, Trivy, gitleaks, promtool and
  `terraform validate` all pass.
- Deployed and verified the image on a local Kubernetes cluster (minikube
  v1.39.0, Kubernetes v1.37.0) with a successful rollout, non-root pod, working
  probes and PVC, and recovery after pod deletion; also verified a live
  read-only Render demo whose mutations return HTTP 403.

## Version 2.0.0 — authenticated platform (feature branch, verified)

- Built a multi-user Flask/SQLAlchemy platform with scrypt password hashing,
  login rate limiting, session expiry, workspace-scoped RBAC, invitations and
  audited CRUD; verified 58 platform tests and 6 Playwright browser workflows
  covering registration, isolation, permissions and CRUD.
- Implemented incidents with severity, ownership, timeline, escalation and
  MTTR from real records, plus SSRF-safe HTTP monitoring with DNS pinning,
  consecutive-failure incident creation and automatic recovery; demonstrated
  against the project's own public health endpoint.
- Added PostgreSQL persistence with Alembic migrations, backup/restore scripts,
  a Docker Compose app/worker/database stack and a Minikube deployment verified
  through pod readiness, Service health and controlled pod recovery.
- Integrated Prometheus metrics, structured JSON logs, Grafana dashboards,
  Loki retention, local Mailpit email and OpenAPI/Swagger UI; measured real
  service checks (HTTP 200, 187–307 ms) and staged load at 10/25/50 concurrent
  users with zero errors and p95 57/110/210 ms on an Apple M4.

## Technical keywords

Python 3.12+, Flask, Gunicorn, SQLite, SQL parameterisation, REST APIs, pytest,
pytest-cov, Ruff, Docker, Docker Compose, GitHub Actions, gitleaks, pip-audit,
Trivy, Syft/CycloneDX SBOM, Prometheus, PromQL, Grafana, Kubernetes, Minikube,
kubectl kustomize, Terraform, AWS fundamentals, Render, CSP, CSRF, API keys,
ProxyFix, structured JSON logging, Flask-Login, Flask-SQLAlchemy, PostgreSQL, Alembic, Flask-Login RBAC, SQLAlchemy, Playwright, Locust, Mailpit, Loki, Swagger UI, OpenAPI 3.0.

## Links

- GitHub repository: <https://github.com/mandalbikash52012-oss/CloudTaskOps>
- Live read-only demo: <https://cloudtaskops.onrender.com>
- CI workflow: [`ci.yml`](.github/workflows/ci.yml)
- Evidence: [`FINAL_VERIFICATION_REPORT.md`](FINAL_VERIFICATION_REPORT.md)

---

## Scope and honest authorship

This is a **self-directed learning portfolio project**, not production work and
not a system owned by an employer or client. Bikash designed, directed,
reviewed, tested and can explain every component. AI tooling assisted with
drafting and explanation; he verified the result by running the commands and
reading the outputs himself. The improvements in this upgrade — loopback-only
local ports, a generated Grafana password (no `admin/admin`), explicit session
cookie flags, constant-time API-key comparison, a same-origin redirect helper,
removal of unused `python-dotenv`, a corrected Prometheus rule path and
low-traffic error-rate expression, Terraform variable validation, Compose
resource limits and expanded CI gates — were made and re-verified in this
project. Nothing here is claimed as professional production ownership.

### Implemented, demonstrated, and future work

- **Implemented and verified locally:** Flask app factory, layered data access,
  validation, API, security middleware, metrics, Docker image, Compose stack,
  tests, CI configuration, Terraform validation and Prometheus/Grafana config.
- **Demonstrated, not production systems:** the minikube Kubernetes deployment
  and the free-tier Render service. Both were real, working deployments used
  for learning and demonstration, with sample data only. Terraform was
  **validated but never applied**; no AWS resources were created. The Docker
  image was built and tested on `linux/arm64` only — `linux/amd64` was not built
  or tested here.
- **Future work, deliberately not done:** PostgreSQL persistence, user
  authentication and per-user tasks, rate limiting, audit logging, Alembic
  migrations, multiple Gunicorn workers with multiprocess metrics, and
  automated deployment. There are no measured performance gains, satisfaction
  scores, selection percentages or real user numbers.

## LinkedIn project description

I built CloudTaskOps as a self-directed portfolio project to connect the cloud
and DevOps tools I was learning into one working system. At its core is a
modular Flask task manager with SQLite, a documented REST API, health and
readiness probes and Prometheus metrics. Around it I added a layered service and
repository architecture with parameterised SQL, a multi-stage non-root Docker
image, and a GitHub Actions pipeline that runs a Python 3.12/3.13 test and lint
matrix, a secret scan, and a container build, smoke test and vulnerability scan.
I then built a separate authenticated v2 platform with Flask-Login,
PostgreSQL, workspace-scoped RBAC, projects, Kanban tasks, incidents, SSRF-safe
service monitoring, background jobs and a versioned REST API. I verified 91 v1
tests, 58 v2 tests and 6 Playwright browser workflows, staged load at 10/25/50
users with zero errors, real service checks against my own public health
endpoint, backup/restore, Minikube pod recovery, and a live read-only v1 demo
on Render whose write requests are rejected with HTTP 403.

The project taught me how application code, testing, containers, CI/CD,
observability and deployment fit together, and how to read logs and fix real
failures — including a false positive from a stale SBOM in a Trivy scan and a
read-only enforcement gap in the public demo. This was a learning project I
designed and verified myself, with AI tools assisting in drafting; I am now
looking for an internship where I can apply these habits and learn from a real
team.

## 30-second self-introduction

> "My name is Bikash Mandal. I am a final-year B.Tech Computer Science student
> specialising in Artificial Intelligence and Machine Learning. I am building a
> foundation in cloud and DevOps, and I built a self-directed project called
> CloudTaskOps: a Flask task manager with a REST API, SQLite, a Docker image, a
> GitHub Actions pipeline and Prometheus monitoring. I verified 91 tests with
> 94.6% branch coverage, deployed it to a local Kubernetes cluster and to a
> read-only Render demo, and learned to troubleshoot real CI and deployment
> failures. I am looking for an internship where I can keep learning from a
> real team and contribute to real infrastructure."

Keep it to four or five sentences. Stop when you reach the last line.

## Two-minute technical project explanation

> "CloudTaskOps is a task manager I built to connect the tools I was learning
> into one understandable system. The browser and API clients reach Gunicorn,
> which runs the Flask application factory. Inside the app, request middleware
> sets security headers, checks CSRF on web forms, enforces the API key on
> `/api` routes, and measures request time. Web routes and API routes call a
> TaskService that validates input and applies business rules. The service
> calls a TaskRepository, which is the only place that builds SQL. Everything
> is parameterised, and updates use a whitelist of editable columns, so user
> input is never treated as SQL code. Errors are centralised: expected failures
> become structured JSON with a stable code, and my logs are one JSON object
> per line.
>
> I verified the app with 91 automated tests and 94.6% branch coverage, using a
> temporary database per test. The container is a multi-stage image running as
> a non-root user with a Python health check; on my machine the local ports are
> bound to loopback only. CI has three jobs: a Python 3.12/3.13 lint and test
> matrix with a 90% coverage gate, a gitleaks secret scan, and a container job
> that builds, smoke-tests, scans with Trivy and generates a CycloneDX SBOM.
> The workflow validates code but never deploys.
>
> For monitoring, Prometheus scrapes `/metrics`; I use one Gunicorn worker with
> four threads because the metrics are in-process, and multiple workers would
> need a multiprocess directory. I also deployed the image for real on a local
> minikube cluster with one replica, liveness and readiness probes, a PVC for
> SQLite and a non-root security context; the pod reached 1/1 Running with zero
> restarts and came back after I deleted it. A free Render service runs in
> read-only demo mode. Terraform and the alert rules were validated but not
> applied to paid infrastructure; PostgreSQL, authentication and automated
> deployment are future work."

## Five-minute live demonstration script

Run these from a fresh clone. Use two terminals: one for the server, one for
commands. Say the narration out loud; do not read it.

1. **0:00–0:30 — Architecture.** Open [`README.md`](README.md) and show the
   Mermaid diagram. Say: "Browser → Gunicorn → Flask app factory → middleware →
   web/API routes → TaskService → TaskRepository → SQLite."

2. **0:30–1:15 — Start the app.** In terminal 1 run:

   ```bash
   git clone https://github.com/mandalbikash52012-oss/CloudTaskOps.git
   cd CloudTaskOps
   python3 -m venv .venv && source .venv/bin/activate
   python -m pip install -r requirements.txt -r requirements-dev.txt
   python run.py
   ```

   Expected: the app listens on `http://127.0.0.1:5000` (loopback only).
   Open that URL and show the dashboard, summary cards, progress bar, theme
   toggle and sample tasks. Point out that the data is labelled as sample data.

3. **1:15–2:15 — Web CRUD and validation.** Create a task in the form, then edit
   and complete it, then delete it with the confirmation dialog. In terminal 2:

   ```bash
   curl -s http://127.0.0.1:5000/health
   curl -s http://127.0.0.1:5000/ready
   curl -s http://127.0.0.1:5000/api/tasks | python3 -m json.tool
   curl -s http://127.0.0.1:5000/api/stats | python3 -m json.tool
   curl -s -o /dev/null -w '%{http_code}\n' -X POST \
     -H 'Content-Type: application/json' \
     -d '{"title":"Demo task","priority":"urgent"}' \
     http://127.0.0.1:5000/api/tasks
   ```

   Expected: `health` and `ready` return 200 with JSON; `api/tasks` and
   `api/stats` return 200; the invalid priority returns HTTP 400 with a
   structured validation error. Mention CSRF tokens on forms and the JSON
   requirement plus optional API key for API mutations.

4. **2:15–3:00 — Metrics and security.** Show the first lines of
   `curl -s http://127.0.0.1:5000/metrics` and point out
   `cloudtaskops_http_requests_total`. Explain the bounded labels and the one
   worker / four threads choice. Then show `grep` output for the CSP, CSRF and
   `compare_digest` lines in [`app/middleware.py`](app/middleware.py).

5. **3:00–4:00 — Tests and container.** In terminal 2:

   ```bash
   python -m pytest -q --cov=app
   ruff format --check app tests run.py wsgi.py && ruff check app tests run.py wsgi.py
   docker build -t cloudtaskops:local .
   docker run -d --name cloudtaskops-demo -p 127.0.0.1:8000:8000 cloudtaskops:local
   curl -s http://127.0.0.1:8000/health
   docker exec cloudtaskops-demo whoami
   docker exec cloudtaskops-demo python -c 'import os; print(os.getuid())'
   docker rm -f cloudtaskops-demo
   ```

   Expected: 91 tests pass with 94.6% branch coverage; Ruff reports clean;
   the image builds on `linux/arm64`; `/health` returns 200; `whoami` prints
   `appuser` and the uid is non-root. State plainly that `linux/amd64` was not
   built or tested.

6. **4:00–5:00 — CI and deployments.** Show the three job names in
   [`.github/workflows/ci.yml`](.github/workflows/ci.yml) and name the green run
   IDs `48745450122`, `48745924036` and `48755275521`. Explain that CI only
   validates and never deploys. Show the live demo
   <https://cloudtaskops.onrender.com>: `GET /health`, `/ready` and `/api/tasks`
   return 200, a mutation returns 403, and security headers are present. Finish
   with the local Kubernetes story: `kubectl apply -k k8s/` on minikube v1.39.0
   / Kubernetes v1.37.0 produced a 1/1 Running pod with zero restarts, a Bound
   PVC and successful `port-forward` connectivity, and the pod recovered after
   a controlled deletion. Say what is still future work: PostgreSQL, login and
   automated deployment.

Practise until you can do this without looking at notes.
