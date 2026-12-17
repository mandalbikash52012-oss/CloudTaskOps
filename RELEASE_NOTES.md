# Release — CloudTaskOps v2.0.0

**Status:** released. PR #2 merged into `main` and `v2.0.0` published on
2026-12-14; no public deployment of v2 was performed (live demo still serves
read-only v1). Full notes: [`RELEASE_NOTES_v2.0.0.md`](RELEASE_NOTES_v2.0.0.md).

## Highlights

- Premium responsive SaaS UI with the required midnight/indigo/sky/emerald/
  amber/red design system, light/dark themes, professional icons and reusable
  components.
- Authenticated multi-user platform: workspaces, RBAC, projects, tasks,
  Kanban, incidents, service monitoring, jobs, REST API, OpenAPI/Swagger UI,
  reports and audit logs.
- Real PostgreSQL persistence with Alembic migrations, backup/restore, a
  separate labelled demonstration workspace and genuine monitoring data.
- GitHub Actions: 5 checks, all passing on the latest PR commit.
- Verified: 91 v1 tests, 62 v2 tests, 6 Playwright E2E tests, Ruff,
  pip-audit, Gitleaks and Trivy clean.
- Local performance (M4/16 GB): 10/25/50 users, 0 errors, p95 57/110/210 ms.

## Known limitations

- Single Gunicorn worker is enforced because rate limiting and metrics are
  per-process; multiple public replicas require shared storage.
- Loki retention is configured locally (1 week) but not production-hardened.
- v2 is merged and released but not publicly deployed; the public website is
  the original read-only v1 demo.

## Release procedure

Review PR #2 → approve → merge to `main` → tag `v2.0.0` → deploy staging with
`render.staging.yaml` only after separate approval. The merge and tag
completed on 2026-12-14; staging deployment is still pending. Rollback
instructions are in `docs/DEPLOYMENT_ROLLBACK_PLAN.md`.
