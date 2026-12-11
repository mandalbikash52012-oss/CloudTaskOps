# Security implementation and verification report

This document records the security controls that are actually implemented in
CloudTaskOps, the commands used to check them, and the results that were observed.
It is written in plain language: each control says **what** it does and **why**
that helps.

> CloudTaskOps is a **demonstration project**, not a production service. This
> report is not a claim of production readiness. The separate
> [root security policy](../SECURITY.md) covers supported versions and how to
> report a vulnerability privately.

For step-by-step recovery procedures, see the [runbook](RUNBOOK.md). For common
error messages, see [troubleshooting](TROUBLESHOOTING.md).

---

## 1. Control inventory

The table below lists the controls in the code as it exists today. "Where" points
to the file you can read to confirm the behaviour.

| Area | Control | Why it works | Where |
|------|---------|--------------|-------|
| SQL access | All queries use bound parameters (`?`). Column names that may be updated come from a fixed whitelist. | User text can never be read as SQL code. The whitelist stops a caller from changing a column they should not touch. | `app/db/`, `app/services/task_service.py` |
| Input validation | Every form and API field is checked for type, length, allowed priority, ISO date and boolean value. Bad fields produce a structured `error.details` response. | Rejects malformed or hostile input early, before it reaches the database or the page. | `app/services/validation.py`, `app/errors.py` |
| Cross-site scripting (XSS) | Jinja2 autoescaping is on in templates. The frontend never writes untrusted text with `innerHTML`. A strict Content-Security-Policy allows scripts only from the same origin and blocks inline scripts. | Even if a string contained HTML, it is shown as text, and the browser refuses to run injected scripts. | templates, static JavaScript, `app/middleware.py` |
| CSRF (browser forms) | Each browser session gets a random token, checked with `secrets.compare_digest` on POST/PUT/PATCH/DELETE to non-API paths. | A third-party page cannot submit a form on the user's behalf because it cannot read the token. Constant-time comparison avoids timing leaks. | `app/middleware.py` |
| API access control | `/api/*` requests require an `X-API-Key` header **only when `API_KEY` is set**. The header is compared with `secrets.compare_digest`. API mutations require a JSON body. Health, readiness and metrics stay public. | A shared token blocks casual API writes, while monitoring tools need no credentials. The JSON requirement prevents a simple cross-site form from forging an API call. | `app/middleware.py`, `app/api/routes.py` |
| Read-only demonstration | With `DEMO_MODE=true`, every POST, PUT, PATCH and DELETE gets HTTP 403 **before** API-key or CSRF checks; mutation controls are hidden in the UI. | One guard covers both web forms and the JSON API, so a public demo cannot be changed by anyone. This is a compensating control, **not authentication**. | `app/middleware.py`, templates |
| Secure headers | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Content-Security-Policy`, `Permissions-Policy` and `Cross-Origin-Opener-Policy` are set on every response. `Strict-Transport-Security` (HSTS) is added only when the request is secure. | Stops MIME sniffing, clickjacking, leaky referrers and unnecessary browser features. HSTS is not sent over plain local HTTP, where it would be meaningless. | `app/middleware.py` |
| Request size limit | `MAX_CONTENT_LENGTH` defaults to 1 MiB; larger bodies get HTTP 413. | Limits memory use and the size of input an attacker can send. | `app/config.py` |
| Session cookies | `HttpOnly`, `SameSite=Lax`, and `Secure` auto-detected from the proxy-aware request scheme. | JavaScript cannot steal the cookie, it is not sent on cross-site POSTs, and it is marked Secure over HTTPS. `ProxyFix` makes HTTPS detection correct behind Render's proxy. | `app/config.py`, `app/middleware.py`, `app/__init__.py` |
| Redirect safety | After a form action, a `Referer` redirect is followed only if it is same-origin (or relative). | A hostile page cannot send the user back to its own site after a state change. | `app/web/routes.py` |
| Errors | Unexpected exceptions are logged on the server and return a generic message. Stack traces and secrets are never returned to the client. | Prevents information disclosure through error pages. | `app/errors.py` |
| Container | Multi-stage build, non-root `appuser`, no build tools in the runtime image, no baked-in credentials. | Reduces the impact of a container breakout and keeps secrets out of the image. | `Dockerfile` |
| Dependencies | Versions are pinned. `pip-audit` checks Python packages and Trivy scans the built image in CI. | Known-vulnerable versions are caught before a change is merged. | `requirements*.txt`, `.github/workflows/ci.yml` |
| Secrets in Git | `k8s/secret.yaml`, `terraform/*.tfvars`, `.env` and `monitoring/.env` are git-ignored; Gitleaks scans history in CI. | Real credentials cannot be committed accidentally, and accidental commits are detected. | `.gitignore`, `.gitleaks.toml`, `.github/workflows/ci.yml` |

---

## 2. Secret-handling rules

Follow these rules every time you work with this repository.

1. **Never commit a real secret.** The ignored files are `k8s/secret.yaml`,
   `terraform/*.tfvars`, `.env` (and `.env.*`), and `monitoring/.env`. Only the
   `*.example` templates are tracked. Check with `git status` before committing.
2. **Generate values locally, never reuse examples.** For the Flask signing key:
   ```bash
   python3 -c "import secrets; print(secrets.token_hex(32))"
   ```
   For the local Grafana admin password:
   ```bash
   python3 -c "import secrets; print(secrets.token_urlsafe(24))"
   ```
3. **Copy templates before starting services.** `cp .env.example .env` for the
   app and `cp monitoring/.env.example monitoring/.env` for monitoring. Edit the
   copies, not the templates.
4. **Grafana has no committed default password.** Compose requires
   `GRAFANA_ADMIN_PASSWORD` to be present in `monitoring/.env`. If it is missing,
   the monitoring stack refuses to start. There is no `admin/admin` default left
   in the repository.
5. **Keep API keys and tokens out of URLs and docs.** The only documented
   `X-API-Key` and Grafana `-u` examples use placeholders; Gitleaks allowlists
   only those exact illustrative commands (see section 5).
6. **If a secret leaks, rotate it.** Replace the value everywhere it is used,
   then remove it from history with a rewrite tool. Tell the repository owner.

---

## 3. Threat model and honest limits

These are things the project **does not** do. They are listed so nobody mistakes
the demonstration for a secured multi-user service.

- **No user authentication or authorisation.** There are no accounts, logins or
  per-user permissions. The public deployment is kept read-only with
  `DEMO_MODE=true`; a writable multi-user deployment would need a real identity
  provider. Read-only mode is a compensating control, not proof of identity.
- **`API_KEY` is one shared token, not a user identity.** Anyone who has it has
  the same access. It is optional and is off by default locally.
- **No rate limiting or abuse controls.** The app does not throttle requests.
  Add a reverse-proxy or gateway rate limit before exposing a writable API to
  untrusted traffic.
- **No audit log of who changed what.** Application logs record request method,
  path, status, duration and task create/update/delete events, but they do not
  record an authenticated actor because there is no actor. There is no tamper-evident
  audit trail.
- **Development default `SECRET_KEY` is insecure.** Set a strong random key
  before sharing the app. The Render blueprint generates one (`generateValue`).
- **SQLite on an ephemeral filesystem loses data on redeploy.** The free Render
  tier spins down when idle and does not have a persistent disk. PostgreSQL is a
  future improvement, not something implemented here.
- **No CSRF token on JSON API calls by design.** Protection relies on the JSON
  content-type requirement plus the optional API key, not on a token.

Do not expose this app publicly with the defaults. The live demo is read-only
for exactly this reason.

---

## 4. Verification: commands and results

Everything below was actually run. The local environment was **macOS (arm64),
Python 3.15.2**. Results are reported as observed.

### 4.1 Tests, formatting and dependency audit

```bash
ruff format --check app tests run.py wsgi.py
ruff check app tests run.py wsgi.py
python -m pytest -v --cov=app --cov-report=term-missing \
  --junitxml=pytest-results.xml --cov-fail-under=90
python -m pip_audit -r requirements.txt --format json
```

Observed: **91 tests pass**, Ruff formatting and lint are clean, branch coverage
is **94.6%**, and pip-audit reports **"No known vulnerabilities found"**. CI
raised the coverage gate from 80% to 90%; this local run clears that gate.

### 4.2 Container image scan (Trivy)

The image was built locally as `cloudtaskops:local` and scanned with Trivy 0.36.0
using `--ignore-unfixed --severity CRITICAL,HIGH`:

```bash
docker build -t cloudtaskops:local .
trivy image --ignore-unfixed --severity CRITICAL,HIGH cloudtaskops:local
```

Observed: **exit code 0 and zero HIGH/CRITICAL findings** in both OS and Python
targets.

Important nuance: Trivy warned **"This OS version is no longer supported by the
distribution: debian 13.8"** and stated that vulnerability detection may be
insufficient. A green scan therefore does **not** prove the image has no
vulnerabilities. It proves only that, at scan time and with a current vulnerability
database, no known **fixed** HIGH or CRITICAL issues were detected in the scanned
targets. Unsupported base images can hide future findings.

### 4.3 Secret scan (Gitleaks)

Gitleaks initially reported **3 false positives** coming from historical
documentation `curl` examples. These were illustrative commands with placeholder
credentials, not real secrets.

The fix was a narrow allowlist in [`.gitleaks.toml`](../.gitleaks.toml) using
`regexTarget = "match"` so only the exact full commands are ignored:

- `X-API-Key: (YOUR_TOKEN|\$API_KEY|REDACTED)`
- `-u (admin:admin|\$GRAFANA_ADMIN_USER:\$GRAFANA_ADMIN_PASSWORD|REDACTED)`

**No default Gitleaks rules were disabled** (`useDefault = true`), and real
secrets are still detected. After the fix: **0 leaks across 4 commits**, including
history (CI checks out with full history).

### 4.4 Software bill of materials (SBOM)

An SBOM was generated with Syft in CycloneDX format, mirroring the
`anchore/sbom-action` step used in CI. It listed **2799 components**. An SBOM is
an inventory, not a security verdict: it helps you find out later whether a new
vulnerability affects a package you shipped.

### 4.5 CI workflow

The workflow in [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) has
three jobs: `lint-and-test` (Python 3.12 and 3.13), `secrets` (Gitleaks) and
`container` (build, smoke test, Trivy gate, SBOM). All third-party actions are
pinned to full commit SHAs, and the workflow uses `permissions: contents: read`.
**Nothing in CI publishes, pushes or deploys anything.**

Historical runs on GitHub Actions:

| Run ID | Result | Note |
|--------|--------|------|
| 48743462559 | Failed | Initial run failed at Trivy: vulnerable Debian OS packages plus a stale pip SBOM (`bom.cdx.json`) that reported `setuptools` although it was not installed. |
| 48745450122 | Success | After the fix. |
| 48745924036 | Success | Later verification run. |
| 48755275521 | Success | Later verification run. |

How the original failure was fixed, honestly:

1. **Debian package findings** — the runtime stage now runs `apt-get upgrade`
   and removes unused `setuptools` from the base image.
2. **Stale pip SBOM** — the build deletes `bom.cdx.json` files shipped by pip,
   so Trivy no longer reports packages that are not actually installed. Trivy
   still scans every real package.
3. The coverage gate was also raised from 80% to 90% in the same cleanup.

CI now also uploads JUnit, coverage XML, `pip-audit.json`, the JSON Trivy report
and the CycloneDX SBOM as artifacts.

### 4.6 Live free-tier service

On 2026-12-11 the Render service created from [`render.yaml`](../render.yaml) was
checked with real HTTP requests:

- `/health`, `/ready` and `/api/tasks` returned HTTP 200.
- `POST /api/tasks` returned HTTP 403 (read-only demo mode).
- Response headers included CSP, HSTS, `X-Content-Type-Options: nosniff`,
  `X-Frame-Options: DENY`, `Referrer-Policy` and
  `x-render-origin-server: gunicorn`.

The service runs `DEMO_MODE=true`. The free tier spins down when idle, and its
SQLite data is ephemeral. No payment information was entered and no paid
resources were created. This was a point-in-time check, not an uptime claim.

---

## 5. What scanning proves, and what it does not

| Check | What a green result proves | What it does **not** prove |
|-------|----------------------------|----------------------------|
| pytest + coverage | The tested behaviours work, and most branches are exercised. | Absence of bugs in untested paths. Coverage is not correctness. |
| Ruff | Formatting and lint rules pass. | The code is free of logic errors. |
| pip-audit | No vulnerabilities known to its advisory source at scan time. | Zero vulnerabilities in dependencies, or safety of unpinned transitive packages not checked. |
| Trivy | No known **fixed** HIGH/CRITICAL issues in scanned targets at scan time. | Absence of all vulnerabilities. The Debian 13.8 support warning means detection may be incomplete; unfixed or future issues can exist. |
| Gitleaks | No detected secret patterns in scanned commits. | That no secret was ever used and rotated; scanners can miss unusual formats. |
| SBOM | An accurate inventory of components at build time. | That those components are safe. It is input to a future investigation. |
| Live HTTP probes | The endpoints and headers behaved as expected at the time of the check. | Continuous availability, durability of data, or correct behaviour under attack. |

Security scanning is a set of checkpoints, not a guarantee. Re-run these checks
when dependencies, the base image or the code changes.

---

## 6. Related documents

- [Deployment guide](DEPLOYMENT.md)
- [Runbook](RUNBOOK.md)
- [Troubleshooting](TROUBLESHOOTING.md)
- [Monitoring](MONITORING.md)
- [Root security policy](../SECURITY.md)
- [Previous verification report](../FINAL_VERIFICATION_REPORT.md)
- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [Docker security](https://docs.docker.com/engine/security/)
