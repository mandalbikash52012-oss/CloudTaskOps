# Separate public staging deployment — plan only

**Status:** prepared, **not deployed**. No account changes, payment methods or
cloud resources were created. The existing live site
<https://cloudtaskops.onrender.com> is untouched.

Pricing is from the official Render pricing page fetched on **2026-12-13**:
<https://render.com/pricing>. Re-check before any purchase.

## 1. Hosting requirements

| Component | Requirement | Why |
|-----------|-------------|-----|
| Workspace | Hobby ($0/mo) is sufficient for 3 services; Pro ($25/mo) adds isolated environments, HTTP request logs and 25 GB bandwidth | Staging should be isolated; Pro is recommended if other people access it |
| Web service | Docker runtime, `Dockerfile.platform`, `1c-2g` — **$25/mo** | Gunicorn with 2 workers/4 threads needs ~2 GB RAM |
| Background worker | Docker runtime, same image, `0.5c-512mb` — **$7/mo** | Polls the DB job queue, service checks, escalation and retention |
| PostgreSQL | `0.5c-1g` — **$19/mo** | Managed DB, logical exports, 1 GB RAM; free DB expires after 30 days and is unsuitable |
| Storage | Included; extra DB storage **$0.30/GB/mo** | Backups and retention |
| Bandwidth | 5 GB included on Hobby, then **$0.15/GB**; Pro includes 25 GB | Metrics/docs traffic is low |
| Domains | 2 custom domains included; extra **$0.25/domain/mo** | Optional |
| TLS | Included automatic TLS | No extra cost |

### Exact monthly cost (recommended staging)

| Item | Monthly |
|------|---------|
| Hobby workspace | $0 |
| Web `1c-2g` | $25 |
| Worker `0.5c-512mb` | $7 |
| Postgres `0.5c-1g` | $19 |
| **Total (before usage overages)** | **$51/month** |

Cheaper development-only option: web `0.5c-512mb` ($7) + worker $7 + Postgres
`0.1c-256mb` ($6) = **$20/month**, but 256 MB Postgres is tight and not
recommended for staging.

Do **not** use free compute for staging: free web services sleep after 15 idle
minutes, have ephemeral filesystems, and free Postgres expires after 30 days.

## 2. Security requirements before exposing staging

- `REGISTRATION_ENABLED=false` — no unrestricted public registration.
- `SESSION_COOKIE_SECURE=true` — HTTPS-only session cookies.
- `PLATFORM_SECRET_KEY` generated, never committed.
- `GITHUB_WEBHOOK_SECRET`, `SMTP_*` supplied through Render secrets (sync: false).
- Create accounts manually; invitations add users to workspaces.
- Keep `/platform/metrics`, Grafana, Prometheus and Loki on private/local
  networks — never publish admin interfaces.
- Keep `autoDeployTrigger: off`; every deploy is a manual decision.

## 3. Steps (requires your explicit approval)

1. Create a **new Render workspace or project** named `cloudtaskops-staging`.
2. Apply `render.staging.yaml` from a dedicated branch or tag. Fill prompted
   secrets in the dashboard; never commit them.
3. Confirm all three resources are on the paid plans above.
4. Run `python platform_cli.py init-db` once through a one-off job or deploy
   command, then create the first admin account locally and add it to the
   workspace.
5. Verify `/platform/health`, `/login` (200), `/register` (403),
   `/api/v1/status` (200 with a token; 401 without).
6. Test one signed GitHub webhook delivery and one in-app notification.
7. Record the staging URL only after verification.

## 4. What remains unverified

No staging service was created, no credentials were configured, no payment
method was added, and no live staging URL is claimed. This document is a
prepared plan, not a deployment result.
