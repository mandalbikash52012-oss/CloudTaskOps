# Safe merge plan — PR #2 into main

**Status:** prepared. Do not merge without explicit approval.

## Pre-merge checklist

- [x] PR #2 open from `feature/enterprise-platform` to `main`.
- [x] Latest commit pushed; all GitHub Actions checks pass.
- [x] 91 v1 tests, 62 v2 tests, 6 Playwright E2E tests pass locally.
- [x] Ruff, pip-audit, Gitleaks and Trivy clean.
- [x] No secret file, `.env`, database or credential committed.
- [x] Public demo configuration prepared and locally tested at 512 MB.
- [ ] Final human review of PR diff.

## Merge procedure (after approval)

```bash
git checkout main
git pull origin main
git merge --no-ff feature/enterprise-platform -m "Merge v2 enterprise platform"
git push origin main
git tag -a v2.0.0 -m "CloudTaskOps v2.0.0"
git push origin v2.0.0
```

Use GitHub's merge button with "Create a merge commit" if preferred. Do not
squash if phase history is useful for the portfolio.

## Post-merge verification

```bash
git checkout main && git pull
.venv/bin/python -m pytest tests -q
.venv/bin/python -m pytest tests_platform -q
.venv/bin/python -m pytest tests_e2e -q
```

Confirm GitHub Actions on `main` is green before any deployment change.

## Rollback

1. Revert the merge commit: `git revert -m 1 <merge-commit>` and push.
2. Or reset locally to `052489b` (previous `main`) and force-push only with
   explicit approval (not recommended on a shared branch).
3. Render rollback: select the last known-good deploy in the dashboard.
4. The public demo has no attached database volume; reverting the service
   configuration restores v1 without data migration.
5. Local v2 data lives in `cloudtaskops_platform-db-data` and is untouched by
   the merge or a Render rollback.

## Deployment boundary

Merging into `main` does **not** deploy anything: Render `autoDeployTrigger` is
`off` in both `render.yaml` and `render.demo.yaml`. Replacing the live website
with the v2 public demo remains a separate manual action requiring approval.
