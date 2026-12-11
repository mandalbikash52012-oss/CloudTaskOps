# CloudTaskOps — Implementation Plan

**Author:** Bikash Mandal  
**Repository:** `https://github.com/mandalbikash52012-oss/CloudTaskOps`  
**Created:** 2026-12-11  
**Status:** Working plan (phases 1–8)

---

## Guiding principles

1. **A working deployment beats a perfect architecture.** Get the app running locally and in a container first; add optional demonstrations afterwards.
2. **Honesty over claims.** Nothing is called “passed”, “deployed” or “verified” unless it was actually executed and observed in this environment.
3. **Nothing external without permission.** No cloud resources, no paid services, no credential use, no publishing to a remote repository without explicit authorisation.
4. **Beginner-friendly.** Code is deliberately readable, commented and explained in `BEGINNER_GUIDE.md`.
5. **Free and open-source tools only.**

---

## Phase 1 — Application and database (core)

| Item | Purpose |
|------|---------|
| `app/config.py` | Environment-based configuration (DATABASE_PATH, SECRET_KEY, feature flags). |
| `app/db/database.py` | SQLite connection management, schema creation, demo seed data, safe teardown. |
| `app/models/task.py` | `Task` dataclass + `TaskRepository` with parameterised CRUD queries. |
| `app/services/validation.py` | Server-side validation helpers raising `ValidationError`. |
| `app/services/task_service.py` | Business logic layer between routes and repository. |
| `app/errors.py` | Centralised error handlers (JSON for API, HTML for web). |
| `app/__init__.py` | Application factory wiring everything together. |
| `run.py`, `wsgi.py` | Local runner and production WSGI entry point. |

**Verification:** create the venv, install dependencies, run a Python smoke script that creates/updates/deletes a task.

## Phase 2 — Professional UI/UX

| Item | Purpose |
|------|---------|
| `app/templates/base.html` | Shared layout: sidebar, topbar, footer, theme toggle. |
| `app/templates/index.html` | Dashboard with summary cards, progress bar, task table, filters, modals. |
| `app/templates/error.html` | Friendly error page. |
| `app/web/routes.py` | Server-rendered web routes with CSRF-protected forms. |
| `app/static/css/styles.css` | SaaS-style responsive design, light/dark themes via CSS variables. |
| `app/static/js/app.js` | Theme switch, modal confirmation, toasts, client-side search enhancement. |

**Verification:** start Flask, fetch `/`, check HTML contains branding and sample tasks.

## Phase 3 — Local testing

| Item | Purpose |
|------|---------|
| `tests/conftest.py` | Isolated temp-database fixtures. |
| `tests/test_*.py` | Startup, CRUD, API, validation, DB, health, security tests. |
| `pyproject.toml` | Ruff + pytest configuration. |
| `requirements-dev.txt` | Pinned test/lint dependencies. |

**Verification:** run `pytest --cov=app --cov-report=term-missing`, fix all failures, report **actual** coverage.

## Phase 4 — Containerisation

| Item | Purpose |
|------|---------|
| `Dockerfile` | Multi-stage, non-root, health check, small image. |
| `docker-compose.yml` | Local app + persistent volume + env config. |
| `.dockerignore` | Keep build context clean. |

**Verification:** `docker build`, `docker compose up -d`, hit `/health` and `/ready`.

## Phase 5 — CI/CD and security

| Item | Purpose |
|------|---------|
| `.github/workflows/ci.yml` | Checkout → setup → deps → lint → unit/integration → coverage → Docker build → smoke → scans. |
| `SECURITY.md` | Threat model and controls. |
| Issue templates | Bug report and feature request. |

**Verification:** YAML syntax check locally where possible; no remote push or deployment.

## Phase 6 — Cloud deployment preparation (Render)

| Item | Purpose |
|------|---------|
| `render.yaml` | Free web service definition using Docker + Gunicorn. |
| `docs/DEPLOYMENT.md` | Verified-from-official-docs Render walkthrough, limits, troubleshooting. |

**Verification:** fetch current official Render docs before writing; no account changes or deployments.

## Phase 7 — Optional demonstrations

| Item | Purpose |
|------|---------|
| `k8s/*.yaml` | Namespace, ConfigMap, PVC, Deployment, Service, Kustomization. |
| `terraform/*.tf` | Demonstration VPC/EC2/SG only — never applied here. |
| `monitoring/*` | Prometheus config, alert rules, Grafana dashboard + provisioning. |
| `app/metrics.py`, `app/middleware.py` | Prometheus metrics, secure headers, request instrumentation. |

**Verification:** `kubectl apply --dry-run=client`, `terraform fmt -check` + `terraform validate`, Prometheus config check via Docker if available, `/metrics` curl.

## Phase 8 — Documentation and interview preparation

| Item | Purpose |
|------|---------|
| `README.md` | Exceptional project README (overview → deployment → known limits). |
| `docs/ARCHITECTURE.md` | Mermaid architecture diagram and data flow. |
| `docs/API.md`, `docs/openapi.yaml` | REST API docs, examples, OpenAPI spec. |
| `docs/TROUBLESHOOTING.md` | Error-first troubleshooting guide. |
| `INTERVIEW_GUIDE.md` | 50 Q&A + scripts + HR/KubeNine/AI-code questions. |
| `RESUME_PROJECT.md` | ATS-friendly resume content. |
| `BEGINNER_GUIDE.md` | File-by-file, command-by-command explanation + exercises. |
| `FINAL_VERIFICATION_REPORT.md`, `MANUAL_STEPS_CHECKLIST.md` | Honest results + remaining manual actions. |

---

## Phase status tracker

| Phase | Status | Notes |
|-------|--------|-------|
| 1 — App + DB | Complete ✅ | Application factory, SQLite layer, service/repository/validation. |
| 2 — UI/UX | Complete ✅ | Responsive dashboard, themes, dialogs, toasts; screenshots captured. |
| 3 — Tests | Complete ✅ | 82 passing tests, 94.0% coverage; Ruff checks pass. |
| 4 — Docker | Complete ✅ | Multi-stage non-root image built and smoke-tested on arm64. |
| 5 — CI/CD + security | Complete ✅ | Workflow written and locally validated; GitHub run not performed. |
| 6 — Render prep | Complete ✅ | Official docs checked; config written; deployment not performed. |
| 7 — K8s/TF/Monitoring | Complete ✅ | Manifests validated; Terraform validated; monitoring stack verified locally. |
| 8 — Documentation | Complete ✅ | All requested docs, including 50 interview Q&A and beginner guide. |

> This table is updated with real results only. See `FINAL_VERIFICATION_REPORT.md`.
