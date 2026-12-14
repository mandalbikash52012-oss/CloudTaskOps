# Zero-cost launch recommendation

## Decision

**Keep the authenticated v2 platform local.** Do not expose it publicly at zero
cost in its current form.

Reasons:

- Free Render web services sleep after 15 idle minutes and have ephemeral
  filesystems; free PostgreSQL expires after 30 days.
- The platform needs a worker, a managed database and secure session cookies.
- Public monitoring targets and unrestricted registration would create SSRF
  and abuse risks.
- Exposing the MacBook through a tunnel is explicitly not acceptable.

## What remains public

- The original v1 read-only demo: <https://cloudtaskops.onrender.com>
- Its data is sample data; mutations return HTTP 403.

## Optional zero-cost portfolio showcase

A static GitHub Pages site is acceptable **only** if clearly labelled as a
portfolio showcase, not the functioning enterprise application. It may contain:

- Genuine screenshots from `docs/screenshots/`
- The Mermaid architecture diagram
- Links to this repository and the live v1 demo
- Verified test and CI results

No secrets, admin interfaces, database endpoints or monitoring dashboards may
be exposed. GitHub Pages has not been enabled; it requires a separate approval.

## If a real deployment is approved later

Use `render.staging.yaml`, `docs/STAGING_DEPLOYMENT.md` and
`docs/DEPLOYMENT_ROLLBACK_PLAN.md`. Estimated cost is $51/month (Hobby
workspace + $25 web + $7 worker + $19 Postgres). No resources were created and
no payment method was supplied during this work.
