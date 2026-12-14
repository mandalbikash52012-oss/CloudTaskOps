# Security Policy — CloudTaskOps

## Supported versions

| Version | Supported |
|---------|-----------|
| 1.0.x   | Yes       |

This is a **demonstration project**, not a production service. It intentionally
ships with sample data and a development default signing key so it can be run
locally with zero setup. Do not expose it publicly with those defaults.

## Reporting a vulnerability

If you find a security issue, please open a private security advisory on the
GitHub repository rather than a public issue. Include the affected version,
steps to reproduce, impact and any suggested fix. Do not include real secrets.

## Security controls implemented

| Area | Control |
|------|---------|
| Database access | All SQL uses bound parameters (`?`). No string interpolation of user input into SQL. Column names in `UPDATE` come from a fixed whitelist. |
| Input validation | `app/services/validation.py` validates every API/form field: type, length, allowed priority, ISO date and boolean parsing. Invalid fields produce structured errors. |
| XSS | Jinja2 autoescaping is enabled in all templates. The frontend never inserts untrusted strings with `innerHTML`. A strict Content-Security-Policy blocks inline scripts. |
| CSRF | All browser forms include a per-session CSRF token checked with `secrets.compare_digest`. JSON API requests are protected by the JSON content-type requirement and optional API-key authentication. |
| API access control | Setting `API_KEY` requires the `X-API-Key` header on every `/api/*` request. `/health`, `/ready` and `/metrics` stay public so monitoring works without credentials. |
| Read-only demo | With `DEMO_MODE=true`, every POST/PUT/PATCH/DELETE is rejected with HTTP 403 before API-key and CSRF checks; mutation controls are hidden in the UI. This is the mode used by the public Render service. |
| Secure headers | `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Content-Security-Policy`, `Permissions-Policy` and `Cross-Origin-Opener-Policy` are set on every response. HSTS is added for HTTPS requests. |
| Request size | `MAX_CONTENT_LENGTH` defaults to 1 MiB; oversized bodies receive HTTP 413. |
| Secrets | No passwords or API keys are hardcoded. All sensitive values come from environment variables and are listed (empty) in `.env.example`. `.env` is git-ignored. |
| Container | The image runs as the non-root user `appuser`, contains no build tools, and uses a multi-stage build. No credentials are baked into the image. |
| Dependencies | Versions are pinned. `pip-audit` scans them in CI; Trivy scans the built image. |
| Errors | Unexpected exceptions are logged server-side and return a generic message to the client. Error details never include stack traces or secrets. |
| Proxy handling | `ProxyFix` honours `X-Forwarded-Proto` so HTTPS detection and secure cookies work behind Render's reverse proxy. |
| Session cookies | `HttpOnly` and `SameSite=Lax` are explicit; `Secure` is set automatically when the request is detected as HTTPS. |
| Redirects | The web "complete" route follows only same-origin or relative `Referer` values. |
| Local exposure | Application and monitoring ports bind to `127.0.0.1` by default; Grafana requires a locally generated password from `monitoring/.env`. |
| Supply chain | Gitleaks secret scan, pip-audit, SHA-pinned actions, Trivy image gate and a CycloneDX SBOM run in CI. |

## v2 platform-specific controls

- Authentication: scrypt password hashing, login lockout, session rotation on
  login and password change, `HttpOnly`/`SameSite=Lax` cookies and `Secure`
  cookies when configured behind TLS.
- Authorization: workspace-scoped queries, role checks on every mutating route,
  and validation that assigned users, owners and services belong to the same
  workspace.
- Registration can be disabled (`REGISTRATION_ENABLED=false`) for staging.
- API bearer tokens, per-token rate limiting, CSRF on all web forms, strict
  CSP with no inline scripts/styles, SQL parameterisation and Jinja autoescaping.
- SSRF protection: DNS resolution, public-IP validation, `curl --resolve`
  pinning, redirects disabled, timeouts and body-size caps.
- Webhook HMAC-SHA256 verification and delivery-ID deduplication.
- **Single-replica limitation:** rate limiting and Prometheus metrics are held
  in process memory. The container and Kubernetes manifests enforce one Gunicorn
  worker; multiple replicas require shared rate-limit/metric storage.
- Loki local retention is configured to 1 week with the compactor enabled;
  this is a local demonstration setting, not a production log pipeline.
- Admin interfaces (PostgreSQL, Prometheus, Grafana, Loki, Mailpit) bind to
  `127.0.0.1` only and are never exposed publicly.

## Known limitations (honest disclosure)

- There is **no user authentication or per-user authorisation**. The public deployment is therefore kept read-only with `DEMO_MODE=true`; a writable multi-user deployment would need real access control.
- The development default `SECRET_KEY` is insecure. Set a strong random `SECRET_KEY` before any shared deployment.
- `API_KEY` is a single shared token, not per-user identity. Use a real identity provider for production.
- SQLite on an ephemeral filesystem loses data on redeploy. Use PostgreSQL for durable production storage.
- No rate limiting is implemented. Add one before exposing the API to untrusted traffic.
- The demo has no audit trail of who changed what.

## Safe demonstration checklist

Before sharing a live URL:

1. Set a strong `SECRET_KEY` and a random `API_KEY`.
2. Set `DEMO_MODE=true` and keep `SEED_DEMO_DATA=true` with sample content only.
3. Confirm no real names, emails, tokens or internal hostnames appear in tasks.
4. Keep monitoring dashboards behind your own access controls; never publish Grafana admin credentials.
5. Understand that the service may sleep on a free tier and data may not survive restarts.

## Detailed verification

Control-by-control evidence, scanner limitations and the Gitleaks/Trivy false
positive history are in [docs/SECURITY.md](docs/SECURITY.md) and
[ENGINEERING_AUDIT.md](ENGINEERING_AUDIT.md).

## References

- OWASP Top 10: <https://owasp.org/www-project-top-ten/>
- Docker security: <https://docs.docker.com/engine/security/>
