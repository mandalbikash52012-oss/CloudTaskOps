# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.0.0] — 2026-12-11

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

## Planned (not implemented)
- PostgreSQL persistence, user authentication and per-user task ownership.
- Rate limiting and audit logging.
- Automated cloud deployment behind manual approval.
