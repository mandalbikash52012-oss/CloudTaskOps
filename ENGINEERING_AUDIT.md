# Engineering audit — CloudTaskOps

**Date:** 2026-12-11
**Branch:** `engineering-upgrade` (created from `main` at `ac35d9a`)
**Auditor:** Principal engineering review (this session)
**Scope:** application, data layer, REST API, security middleware, Dockerfile,
Compose, GitHub Actions, Kubernetes, Terraform, Prometheus/Grafana, Render
blueprint, automated tests and documentation.

> Only findings supported by a command or file observed in this repository are
> listed. Claims that could not be verified are marked as gaps, not as defects.
> "Verified" means the command was executed locally in this session unless a
> GitHub run ID or live URL is named.

---

## 0. Baseline achievements re-verified

| Claim | Verification command | Observed result |
|-------|----------------------|-----------------|
| 87 passing tests | `.venv/bin/python -m pytest -q --cov=app --cov-report=term-missing` | `87 passed in 1.03s` |
| 94.4% coverage | same command | `TOTAL 550 Stmts, 23 Miss, 124 Branch, 15 BrPart, 94.4%` |
| Formatting / lint | `ruff format --check ...`, `ruff check ...` | `22 files already formatted`, `All checks passed!` |
| Dependency audit | `.venv/bin/python -m pip_audit -r requirements.txt` | `No known vulnerabilities found` |
| GitHub Actions | GitHub API `/actions/runs` | Runs `48745450122`, `48745924036`, `48755275521` all `conclusion: success` |
| Trivy fix | previous report + green CI run | Run `48745450122` succeeded after base-image patch and stale-SBOM removal |
| Live deployment | `curl` to `https://cloudtaskops.onrender.com` | `/health`, `/ready`, `/api/tasks` 200; `POST /api/tasks` 403 |
| Read-only demo | live mutation probe + 5 tests | `403 {"code":"forbidden", ...}`; tests pass |
| Docker build | `docker build -t cloudtaskops:audit-baseline .` | Succeeded, `linux/aarch64` daemon |
| Terraform | `terraform fmt -check -recursive terraform`, `terraform validate` | Both passed |
| Screenshots | PNG header inspection | 4 real PNGs, 1440x1100 / 500x1000, non-trivial file sizes |

**Conclusion:** the reported achievements are genuine and were reused, not
assumed.

---

## 1. Findings

Severity: **High** (security/exposure or broken guarantee), **Medium**
(correctness, reproducibility or meaningful engineering gap), **Low**
(maintainability/presentation).

### F-01 (High) — Grafana ships with default `admin/admin` credentials on all interfaces

- **Evidence:** `monitoring/docker-compose.monitoring.yml` sets
  `GF_SECURITY_ADMIN_USER: admin`, `GF_SECURITY_ADMIN_PASSWORD: admin` and maps
  `3000:3000`. Prometheus maps `9090:9090` the same way.
- **Risk:** on a machine with an accessible LAN interface, anyone can reach the
  admin UI with the published default password. This contradicts the project's
  "keep admin interfaces private" requirement.
- **Fix:** bind both ports to `127.0.0.1`, require a generated password from an
  untracked local env file, and document that default credentials do not exist.
- **Verification:** `docker compose config` shows `127.0.0.1:3000:3000`; login
  fails with `admin`; a generated password from `.env` works locally.

### F-02 (Medium) — Local application and monitoring ports are not bound to loopback

- **Evidence:** `docker-compose.yml` uses `"8000:8000"`; monitoring compose uses
  `"9090:9090"` and `"3000:3000"`.
- **Risk:** Docker publishes these on `0.0.0.0`, exposing a mutable dev API and
  the monitoring stack to the local network.
- **Fix:** use `127.0.0.1:8000:8000`, `127.0.0.1:9090:9090`,
  `127.0.0.1:3000:3000`. Keep the *container-side* `0.0.0.0` bind in the
  Dockerfile/Render unchanged.
- **Verification:** `docker compose config` and `ss -lntp` (or `lsof -nP -iTCP`)
  show loopback-only listeners.

### F-03 (Medium) — Session cookies do not explicitly set `Secure` and `SameSite`

- **Evidence:** `app/config.py` defines no `SESSION_COOKIE_SECURE`,
  `SESSION_COOKIE_SAMESITE` or `SESSION_COOKIE_HTTPONLY`. Flask defaults are
  `HttpOnly=True`, `SameSite=None` (attribute omitted), `Secure=False`. The CSRF
  token is stored in `session` (`app/middleware.py:33-37`).
- **Risk:** the session cookie can be sent on cross-site requests, and is not
  marked secure on the HTTPS demo. HttpOnly is implicit, not asserted.
- **Fix:** add explicit config fields, default `SameSite=Lax` and `HttpOnly=True`,
  and enable `Secure` via an environment variable set to `true` in `render.yaml`.
- **Verification:** tests asserting `Set-Cookie` contains `HttpOnly; SameSite=Lax`
  locally and `Secure` when enabled.

### F-04 (Medium) — CI omits secret scanning, SBOM generation and security report artifacts

- **Evidence:** `.github/workflows/ci.yml` has checkout, setup, install, Ruff,
  Ruff lint, pytest+coverage, coverage artifact, pip-audit, Docker build, smoke
  test and Trivy scan. There is no secret scan, no SBOM step and no Trivy/pip-audit
  report upload. The Dockerfile comments discuss a stale SBOM, but CI never
  generates one.
- **Risk:** a leaked credential or newly introduced high-risk dependency would
  not be caught by a required gate; evidence is not retained for review.
- **Fix:** add pinned secret-scanning and CycloneDX SBOM steps, upload the Trivy,
  pip-audit, SBOM and JUnit-style reports as artifacts. Keep `contents: read`.
- **Verification:** YAML parse, step order check, and a local Trivy run producing
  a machine-readable report.

### F-05 (Medium) — Kubernetes manifests were rendered but never deployed

- **Evidence:** `FINAL_VERIFICATION_REPORT.md:131` states
  "`kubectl kustomize k8s/` rendered 152 lines ... No cluster was created."
- **Risk:** readiness/liveness probes, the read-only root filesystem and the PVC
  mount were untested against a real scheduler.
- **Fix:** start a local Minikube cluster, load the built image, apply the
  kustomization, verify pod readiness and Service connectivity, then perform a
  controlled pod deletion and observe recovery.
- **Verification:** captured `kubectl` output in `FINAL_VERIFICATION_REPORT.md`.
  If the local environment blocks this, record the exact blocker.

### F-06 (Medium) — Alert rule distorts the error-rate ratio at low traffic

- **Evidence:** `monitoring/alert_rules.yml` uses
  `sum(rate(cloudtaskops_http_errors_total[5m])) /
  clamp_min(sum(rate(cloudtaskops_http_requests_total[5m])), 1) > 0.05`.
- **Risk:** `clamp_min(..., 1)` forces the denominator to 1 for any traffic below
  1 request/second, so the expression reports an absolute error rate rather than
  a percentage and will not fire correctly for realistic low-volume local traffic.
- **Fix:** clamp at a small positive floor (for example `0.001`) so the ratio
  remains a fraction.
- **Verification:** `promtool check rules monitoring/alert_rules.yml` and a
  Prometheus query during controlled traffic.

### F-07 (Medium) — Terraform variables have no validation

- **Evidence:** `terraform/variables.tf` declares `allowed_ssh_cidr` and
  `allowed_app_cidr` with default `203.0.113.10/32` but no `validation` blocks;
  `app_port` accepts any number.
- **Risk:** a user can accidentally set `0.0.0.0/0` for SSH and expose an instance.
  The demonstration should teach safe constraints.
- **Fix:** add `validation` blocks for CIDRs (reject `0.0.0.0/0` for SSH),
  `app_port` (1-65535) and `instance_type`/`project_name` format.
- **Verification:** `terraform validate` plus a deliberately invalid `tfvars`
  checked with `terraform validate -var-file=...` (no apply).

### F-08 (Medium) — Unused runtime dependency

- **Evidence:** `requirements.txt` pins `python-dotenv==1.2.4`;
  `grep -rn "dotenv" app run.py wsgi.py` returned no matches.
- **Risk:** unnecessary code in the image and in the dependency audit surface.
- **Fix:** remove the pin and re-run tests, pip-audit and the container build.
- **Verification:** `pip show`/`grep` shows no import; build and tests still pass.

### F-09 (Low) — Open redirect in the web "complete" route

- **Evidence:** `app/web/routes.py:104` uses
  `redirect(request.referrer or url_for("web.tasks_view"))`.
- **Risk:** the `Referer` header is client-controlled; a crafted link can send a
  user to an external site after a form submission.
- **Fix:** only follow the referrer when its scheme/host match the request.
- **Verification:** a test posting with `Referer: https://evil.example/` asserts a
  same-origin redirect.

### F-10 (Low) — API key compared with a non-constant-time operator

- **Evidence:** `app/middleware.py:66` uses
  `request.headers.get("X-API-Key") != expected_key`.
- **Risk:** theoretical timing side channel; a constant-time comparison is the
  standard control for shared secrets.
- **Fix:** use `secrets.compare_digest`.
- **Verification:** existing API-key tests continue to pass.

### F-11 (Low) — Documentation drift and machine-specific paths

- **Evidence:**
  - `README.md:229` says CI uses `actions/checkout@v4` and
    `actions/setup-python@v5`, but `ci.yml` uses `@v7` for both. GitHub API
    confirms `v7.0.1` exists, so the workflow is valid and the README is wrong.
  - `README.md:199` claims amd64 builds work because base images are multi-arch;
    only `linux/arm64` was built here.
  - An absolute home-directory path from the original author's machine
    (`/Users/<name>/cloudtaskops`) appears in `README.md`,
    `BEGINNER_GUIDE.md`, `docs/KUBERNETES.md`, `docs/TROUBLESHOOTING.md`,
    `docs/TERRAFORM.md`, `docs/MONITORING.md`, `GIT_WORKFLOW.md` and
    `IMPLEMENTATION_PLAN.md`.
- **Risk:** a recruiter or reviewer cannot follow the quick-start on another
  machine; claims outrun evidence.
- **Fix:** replace with `git clone <repo> && cd CloudTaskOps`; state that only
  arm64 was built and tested; correct action versions.
- **Verification:** `grep -R '/Users/'` returns nothing in tracked docs; relative
  link checker reports zero broken links.

### F-12 (Low) — Missing operational documents and architecture records

- **Evidence:** no `docs/adr/`, `docs/RUNBOOK.md`, `docs/SECURITY.md`,
  `docs/SLO.md` or `RELEASE_NOTES.md` exists. Documentation length is concentrated
  in a 405-line README.
- **Risk:** reviewers cannot quickly find decision rationale, incident procedures
  or release evidence.
- **Fix:** add concise ADRs, a runbook, a demonstration SLO, a security report and
  release notes; shorten the README to a recruiter-friendly first screen and move
  tutorials into `docs/`.
- **Verification:** relative-link checker and manual review.

### F-13 (Low) — Development server binds all interfaces by default

- **Evidence:** `run.py` uses `host="0.0.0.0"` with default port 5000.
- **Risk:** `python run.py` exposes an unauthenticated mutable dev server to the
  local network.
- **Fix:** default to `127.0.0.1`, with an opt-in `HOST` environment variable.
- **Verification:** `python run.py` listens on loopback only; Render/Gunicorn and
  Kubernetes are unaffected because they use `wsgi.py` and port 8000.

### F-14 (Medium) — Prometheus config cannot be validated locally

- **Evidence:** `monitoring/prometheus.yml` used the container-absolute path
  `/etc/prometheus/alert_rules.yml`. `promtool check config
  monitoring/prometheus.yml` failed with
  `"/etc/prometheus/alert_rules.yml" does not point to an existing file`, so the
  earlier "valid config" claim was only true inside a running container.
- **Risk:** config changes could break a deployment and only be discovered after
  startup.
- **Fix:** use the relative path `alert_rules.yml`. Prometheus resolves it
  relative to the config file, so it still points to
  `/etc/prometheus/alert_rules.yml` in the container.
- **Verification:** `promtool check config monitoring/prometheus.yml` now reports
  `SUCCESS: 1 rule files found`.

### F-15 (Low) — Compose has no resource restrictions

- **Evidence:** `docker-compose.yml` defines no `cpus`/`mem_limit` for the app.
- **Risk:** a runaway local container can starve the host.
- **Fix:** add modest `cpus` and `mem_limit` values that match the Kubernetes
  requests/limits (0.5 CPU, 512 MiB).
- **Verification:** `docker inspect` shows `NanoCpus`/`Memory`.

---

## 2. Non-findings and deliberate design choices

- **In-process Prometheus metrics with one Gunicorn worker** — intentional and
  documented; avoids a multiprocess metrics directory. Not a defect.
- **SQLite for a read-only free demo** — appropriate; PostgreSQL is a future
  multi-user concern, documented in an ADR.
- **API JSON requests exempt from CSRF** — `_json_body()` requires
  `application/json`, which forces a CORS preflight for cross-origin browsers;
  combined with the optional API key this is a defensible choice for this demo.
- **No authentication** — explicitly disclosed; read-only demo mode is the
  compensating control.
- **No secrets found** in tracked files by the regex scan; `k8s/secret.yaml`,
  `terraform/*.tfvars` and `.env` are gitignored.

---

## 3. Improvement plan (implemented on this branch)

1. Harden local bindings, cookies, redirect handling and constant-time API-key
   comparison (F-02, F-03, F-09, F-10, F-13).
2. Remove the unused dependency and fix the alert expression (F-06, F-08).
3. Add Terraform validation and stronger container/Compose settings (F-01, F-07,
   F-15), and make the Prometheus rule path locally verifiable (F-14).
4. Extend CI with secret scanning, SBOM and report artifacts (F-04).
5. Deploy and test the Kubernetes manifests locally with Minikube (F-05).
6. Restructure documentation and add ADRs, runbook, SLO, security report,
   release notes and an honest verification report (F-11, F-12).

Each item is verified in `FINAL_VERIFICATION_REPORT.md`; no change is claimed as
complete without a recorded command.
