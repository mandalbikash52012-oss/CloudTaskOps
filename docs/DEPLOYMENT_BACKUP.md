# Deployment configuration backup

Captured 2026-12-14 before any live change. No live configuration was modified.

## Source configuration

- `render.yaml` — original free v1 Docker web service (read-only SQLite demo).
- `render.demo.yaml` — proposed free v2 public showcase with the same service
  name `cloudtaskops`, preserving the existing URL.
- `docker-compose.platform.yml` — local PostgreSQL enterprise stack (not
  deployed publicly).

## Live evidence before change

| Check | Result |
|-------|--------|
| `GET https://cloudtaskops.onrender.com/health` | HTTP 200, `database: ok` |
| `GET https://cloudtaskops.onrender.com/` | HTTP 200 |
| `POST https://cloudtaskops.onrender.com/api/tasks` | HTTP 403 |
| Security headers | CSP, HSTS, `nosniff`, `DENY`, `Referrer-Policy` present |
| Screenshot | `docs/screenshots/live-v1-before-v2.png` |

## Secrets policy

No Render API key, webhook secret, database password or session key is stored in
this repository. `PLATFORM_SECRET_KEY` must be generated in the Render dashboard
during deployment. `.env` and `instance/demo*` files are gitignored.

## Rollback artefacts

- Previous main commit: `052489b` (v1 code).
- v2 merge commit: `299685a`.
- GitHub release: <https://github.com/mandalbikash52012-oss/CloudTaskOps/releases/tag/v2.0.0>
- Working local database volume: `cloudtaskops_platform-db-data` (never deleted).
- Render previous deploy: available in the service's **Deploys** tab.
