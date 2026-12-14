## Summary

Adds CloudTaskOps v2.0.0: a premium, authenticated operations platform beside
the existing read-only v1 demo. No merge, deployment or paid resource is
included in this PR.

## Implemented

- Premium responsive UI with light/dark themes, workspace selector, notification
  centre, user menu, breadcrumbs, 18px icons and accessible focus states.
- Auth, workspace-scoped RBAC, projects, tasks, Kanban, incidents, services,
  monitoring, jobs, deployments, reports, audit logs, team, settings.
- PostgreSQL/SQLAlchemy, Alembic migrations, backup/restore and an isolated
  labelled showcase workspace.
- SSRF-safe monitoring, signed webhooks, CSRF, rate limiting, strict CSP and
  sanitised structured logs.
- One-command local demo: `sh scripts/start-demo.sh`.
- Zero-cost public showcase configuration in `render.demo.yaml` with a
  server-side read-only guard, no registration, no worker and no managed DB.

## Verification

- 91 v1 tests, 62 v2 tests, 6 Playwright E2E tests pass.
- Ruff, pip-audit, Gitleaks and Trivy clean on both images.
- GitHub Actions: all 5 checks pass on the latest commit (see report).
- Public demo tested locally under 512 MB: all pages 200, mutations 403, no
  console errors, genuine screenshots in `docs/screenshots/public-demo/`.
- Performance on Apple M4/16 GB: 10/25/50 users, 0 errors, p95 57/110/210 ms.

## Deployment boundary

Merging does not deploy anything: `autoDeployTrigger: off`. Replacing the live
v1 site with the v2 public showcase requires explicit approval. See
`docs/MERGE_PLAN.md`, `docs/PUBLIC_DEMO.md` and
`docs/DEPLOYMENT_ROLLBACK_PLAN.md`.

## Checklist

- [x] No secrets, credentials or database files committed.
- [x] CI green on latest commit.
- [x] Rollback plan documented.
- [ ] Human review and explicit merge approval.
