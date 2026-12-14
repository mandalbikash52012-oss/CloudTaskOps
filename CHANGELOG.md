# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

> Version 1.0.0 is authorised for publication after GitHub Actions verification.
> Release notes are in [RELEASE_NOTES.md](RELEASE_NOTES.md). Nothing is deployed
> by CI.

## [1.0.0] — 2026-12-11

### Professional engineering upgrade (branch `engineering-upgrade`)

#### Added
- `ENGINEERING_AUDIT.md` with 15 evidence-backed findings and verification steps.
- Explicit session cookie configuration: HttpOnly, SameSite=Lax and Secure
  auto-detected behind the HTTPS proxy.
- Secret scanning (Gitleaks), CycloneDX SBOM generation, JUnit and JSON security
  report artifacts in CI; actions pinned to commit SHAs; 90% coverage gate.
- Same-origin redirect helper and constant-time API key comparison.
- Terraform variable validation, Compose CPU/memory limits and loopback-only
  local port bindings.
- A generated Grafana password requirement (`monitoring/.env`) replacing the
  committed default credentials.
- Architecture decision records, `docs/CI.md`, `docs/SECURITY.md`,
  `docs/RUNBOOK.md`, `docs/SLO.md` and `RELEASE_NOTES.md`.
- Regression tests for cookie flags, HTTPS cookie detection and open-redirect
  protection (91 tests total).

#### Changed
- README shortened to a recruiter-friendly first screen; tutorials moved to
  `docs/`; machine-specific paths removed.
- Prometheus rule path made relative so local validation works; low-traffic
  error-rate alert expression corrected.
- CI coverage gate raised from 80% to 90%.

#### Fixed
- Removed unused `python-dotenv` runtime dependency.
- Documented and suppressed three historical Gitleaks false positives with a
  narrow, exact-match allowlist; no default rule disabled.
- Local development server now binds to `127.0.0.1` by default.

#### Verified
- 91 tests pass, 94.6% branch coverage, Ruff clean, pip-audit clean, Trivy
  0 HIGH/CRITICAL, Gitleaks 0 leaks, promtool and Terraform checks pass.
- Real Minikube deployment with readiness, ClusterIP connectivity and pod
  recovery verified; no managed cluster created.

### Added
- Flask application factory with environment-based configuration.
- SQLite database layer with schema creation and clearly-labelled sample data.
- Task model/repository, validation layer and business-logic service.
- Responsive SaaS-style dashboard with light/dark themes, summary cards,
  progress tracking, filters, modals and confirmation before deleting.
- REST API: `GET/POST /api/tasks`, `GET/PUT/DELETE /api/tasks/<id>`,
  `GET /api/stats`, plus `/health`, `/ready` and `/metrics`.
- Centralised structured JSON error handling and JSON request logging.
- CSRF protection, optional API-key access control, secure headers and a
  1 MiB request-body limit.
- Read-only public demonstration mode: `DEMO_MODE=true` rejects every mutation
  method with HTTP 403 and hides mutation controls in the UI.
- Prometheus metrics: request counts, latency, error rate and uptime.
- Pytest suite with 87 tests and branch coverage reporting.
- Multi-stage, non-root Dockerfile, Docker Compose stack and health check.
- GitHub Actions CI: Ruff, pytest, coverage gate, pip-audit, Docker build,
  container smoke test and Trivy image scan.
- Render deployment configuration (`render.yaml`), deployment guide and a
  verified free live service with read-only public demonstration mode.
- Optional Minikube manifests, Terraform demonstration and local Prometheus/
  Grafana stack with an importable dashboard and alert rules.
- README, architecture/API/deployment/troubleshooting docs, interview guide,
  beginner guide and resume content.

### Changed
- GitHub Actions now uses current maintained action major versions and a pinned
  Trivy action release.

### Fixed
- CI Trivy scan: patched vulnerable Debian base packages and removed a stale
  third-party pip SBOM (`bom.cdx.json`) that caused a false `setuptools` CVE
  finding. GitHub Actions run `48745450122` is green.

### Security
- Dependency audit at build time; container image scanning in CI.
- Public deployment protected by read-only mode; all mutation routes verified
  to return 403 while local development retains full CRUD.

## [2.0.0] — Proposed on feature/enterprise-platform

### Added
- Premium responsive SaaS UI with dark mode, workspace selector, notification
  centre, user menu, breadcrumbs and 18px consistent icons.
- Database-derived overview with service health, availability, latency,
  severity distribution, task/project progress, deployments, activity and jobs.
- Separate labelled showcase workspace with sample projects, tasks, incidents,
  services and deployment events.
- One-command `scripts/start-demo.sh` / `scripts/stop-demo.sh` with secure local
  credentials, readiness waits and non-destructive seeding.
- Expanded Playwright workflow tests and Loki retention configuration.

### Fixed
- v1 create dialog reused edit state and filter form targeted wrong view.
- v2 task edit cleared assignee, webhook events were unassigned, CSP blocked
  inline handlers/styles, recent lists unordered, version strings mismatched.
- Cross-tenant FK validation, session fixation, missing ProxyFix, fake
  notification preferences, password change without re-auth.
- Worker healthcheck and PostgreSQL readiness/retry defects.
- Prometheus label summation that displayed zero requests/latency.
- Docker image did not include the OpenAPI file required by Swagger UI.

## Planned (not implemented)
- PostgreSQL persistence, user authentication and per-user task ownership.
- Rate limiting and audit logging.
- Automated cloud deployment behind manual approval.
