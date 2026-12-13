# Pull request: authenticated CloudTaskOps enterprise platform

**Branch:** `feature/enterprise-platform` → `main` (DO NOT MERGE WITHOUT APPROVAL)

## Summary

Adds a separate, authenticated CloudTaskOps platform alongside the existing
public read-only demo. The new application provides users, workspaces,
role-based access, projects, tasks, kanban, incidents, service monitoring,
background jobs, a versioned REST API, PostgreSQL persistence, migrations,
containerisation, Kubernetes manifests, monitoring and automated tests.

The existing live Render application is **not modified**.

## Verification

(See `PLATFORM_VERIFICATION.md` for commands and raw evidence.)

- Original demo: 91 tests pass.
- Platform: 37 tests pass (PostgreSQL and SQLite), 72.3% coverage.
- Browser E2E: 1 Playwright test passes.
- PostgreSQL persistence, backup/restore and container restart verified.
- Docker image, Compose stack and Minikube deployment verified where noted.
- Lint, pip-audit, Gitleaks and Trivy checks executed.

## Risk and limitations

- No automatic deployment is configured.
- Remaining unverified items are listed in `docs/PLATFORM.md` and
  `PLATFORM_VERIFICATION.md`.
- No secret, credential or paid resource is included in this change.

## Checklist for reviewer

- [ ] Confirm no secrets or `.env` files are staged.
- [ ] Confirm CI is green on this branch.
- [ ] Review RBAC and workspace isolation tests.
- [ ] Review SSRF protections in `platform_app/monitoring.py`.
- [ ] Approve merge separately; do not auto-deploy.
