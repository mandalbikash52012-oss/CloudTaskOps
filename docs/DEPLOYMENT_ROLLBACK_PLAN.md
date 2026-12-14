# Deployment and rollback plan (v2.0.0)

## Scope

This plan applies to the **separate staging deployment** of the authenticated
platform. It never touches the existing Render website
<https://cloudtaskops.onrender.com>, which remains the public read-only v1 demo.

## Preconditions (all must be true)

- PR #2 is reviewed and merged only after explicit approval.
- `render.staging.yaml` is reviewed; all `sync: false` secrets are supplied in
  the Render dashboard, never in Git.
- `REGISTRATION_ENABLED=false` and `SESSION_COOKIE_SECURE=true` are set.
- A paid Postgres database is selected; the free one expires after 30 days.
- A verified backup exists (`sh scripts/backup.sh backup.sql`).
- CI for the release commit is green.

## Deploy (manual, staged)

1. Tag the release commit: `git tag v2.0.0 && git push origin v2.0.0`.
2. In Render, create a **new project/workspace**, not the existing one.
3. Apply `render.staging.yaml` from the tagged commit.
4. Fill secrets: `PLATFORM_SECRET_KEY`, `GITHUB_WEBHOOK_SECRET`, `SMTP_*`.
5. Wait for web health `GET /platform/health` → 200 and worker start.
6. Run schema migration/initialisation once.
7. Create the first admin account locally; disable public registration remains.
8. Smoke test:
   - `GET /login` → 200
   - `GET /register` → 403
   - `GET /api/v1/status` → 200 without token; protected endpoints → 401
   - one signed webhook delivery recorded once
   - one in-app notification appears
9. Record the real staging URL only after these pass.

## Monitoring after deploy

- Render health check on `/platform/health`.
- Structured JSON logs and service metrics from the app.
- Keep Prometheus/Grafana/Loki private; no public admin interfaces.
- Watch worker logs for failed jobs and retry exhaustion.

## Rollback

### Application rollback (no database change)

1. In Render, select the previous known-good deploy and click **Rollback**.
2. Confirm `/platform/health` → 200 and a login works.
3. Check structured logs for new errors.

### Database rollback (destructive — last resort)

1. Stop the writer (web and worker) to avoid new writes.
2. Take a fresh backup of the current database before restoring.
3. Restore the previous verified backup:
   `sh scripts/restore.sh backup.sql` (set `BACKUP_ROLE` if roles differ).
4. Restart web and worker; verify record counts and health.
5. Never run this against the public v1 demo database.

### Full service removal

1. Delete the staging web service, worker and database in Render.
2. Remove the staging DNS record and any webhook pointing at staging.
3. Confirm the existing Render website still returns HTTP 200.

## Decision log

No deployment was executed during this verification. No charges were incurred.
Merging to main and public deployment require separate approval.
