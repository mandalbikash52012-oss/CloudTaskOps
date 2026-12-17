# CloudTaskOps v2.0.0 — Release Notes

**Date:** 2026-12-13
**Branch:** `feature/enterprise-platform` (merged into `main` via PR #2)
**Status:** verified locally and in GitHub Actions; merged into `main` on
2026-12-14 and released as `v2.0.0` the same day. **Not publicly deployed** —
the live Render website still serves read-only v1.

## Summary

Version 2.0.0 adds a complete authenticated CloudTaskOps platform alongside
the original public read-only demo. The existing live Render website is not
changed.

## Added

- User registration (with a kill-switch), login/logout, scrypt password hashing,
  session expiry, login rate limiting and profile settings.
- Workspaces with role-based access (owner/admin/member/viewer), invitations,
  membership lists and strict workspace-level data isolation.
- Projects and tasks with priorities, deadlines, assignments, comments, labels,
  search, filters, pagination, CSV export, kanban status transitions and audit
  history.
- Incident management with severity, ownership, open/investigating/mitigated/
  resolved states, timeline, comments, resolution notes, post-incident reviews,
  escalation rules and MTTR from real timestamps.
- SSRF-resistant service monitoring: DNS validation, non-public IP rejection,
  DNS pinning, no redirects, capped timeouts/body size, consecutive-failure
  detection, automatic incident creation and automatic recovery.
- Database-backed background jobs with deduplication, bounded retries, failed
  job tracking, service checks, deadline reminders, escalation and retention.
- Versioned REST API with bearer tokens, pagination, validation, rate limiting,
  OpenAPI 3.0 spec and admin-only local Swagger UI.
- PostgreSQL via SQLAlchemy, Alembic migrations, foreign keys, indexes, backup
  and restore scripts, readiness checks and restart persistence.
- Docker Compose stack (app, worker, PostgreSQL) and Minikube manifests
  (app, worker, PostgreSQL, probes, security contexts, rolling updates).
- Platform Prometheus metrics, structured JSON logs, Loki-ready output,
  Grafana dashboards and alert rules.
- Local Mailpit email notifications with preference opt-outs; no external email
  is sent.
- 62 platform tests (including public-demo mode), Playwright browser E2E tests
  and staged performance tests.

## Fixed during release verification

- `curl` was missing from the platform image, so container-based health checks
  failed silently; the image now installs it.
- Grafana provisioned panels lacked Grafana 12 `custom` field configuration;
  dashboard panels now render.
- An invalid pinned `actions/setup-python` SHA failed CI; corrected to the
  verified commit.
- Duplicate notification preferences on workspace creation caused a UNIQUE
  violation; creation is now guarded.
- Registration kill-switch added so staging can disable public signup.

## Verified achievements

- 91 original tests • 62 platform tests • 6 Playwright E2E.
- Zero-cost public showcase prepared in `render.demo.yaml`, read-only with no
  registration, no worker, no managed database and no exposed admin interfaces.
- GitHub Actions run `49131479786`: all 5 checks pass.
- Minikube: pods ready, Service health 200, controlled pod deletion recovered.
- Real monitoring: healthy check 200/195 ms; 404 failures opened an incident;
  URL correction auto-resolved it.
- Backup/restore: 2,258-line dump restored into an isolated database with
  users=2 and incidents=2.
- Load: 10/25/50 concurrent users, 0 failures, p95 29/79/32 ms.
- Ruff, pip-audit, Gitleaks and Trivy: all clean.
- 20 genuine screenshots in `docs/screenshots-platform/`.

## Known limitations

- Staging deployment is prepared but not deployed; costs are estimates from
  official pricing, not charges incurred.
- Free-tier public demo remains SQLite and read-only; data resets on restart.
- API rate limiting is per-process/in-memory, not distributed.
- Loki retention is not configured for long-term storage.
- No paid cloud resources or public replacement were performed. The merge to
  `main` completed via PR #2 on 2026-12-14.

## Upgrade path

PR #2 was reviewed, merged to `main` on 2026-12-14 and tagged `v2.0.0`. Next
step: deploy the authenticated platform to a separate staging service using
`docs/STAGING_DEPLOYMENT.md` and `docs/DEPLOYMENT_ROLLBACK_PLAN.md`, after
separate approval.
