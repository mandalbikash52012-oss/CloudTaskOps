# Release notes — CloudTaskOps v1.0.0

**Status: published as v1.0.0 on 2026-12-11 after GitHub Actions verification.**
Version `1.0.0` is appropriate because the repository had no prior tags or
releases and the application already reports `1.0.0`.

Verified GitHub runs: PR run `48832050530` and the `main` push run
`48832581150` both completed with `conclusion: success`. All four jobs passed;
the CI reports recorded 91 tests with 0 failures, 0 pip-audit vulnerabilities,
0 Trivy HIGH/CRITICAL findings and a CycloneDX SBOM with 2800 components.

**Date prepared:** 2026-12-11 · **Branch:** `engineering-upgrade`

## Overview

CloudTaskOps is a self-directed portfolio project: a small Flask task manager
surrounded by a working, explainable engineering toolchain. The public demo is
read-only; local development keeps full CRUD. This release records what was
actually implemented and verified, and separates demonstrations from features.

## Implemented features

- Flask application factory with environment-based configuration and ProxyFix
  for Render's HTTPS proxy.
- SQLite repository with parameterised queries, schema creation and clearly
  labelled sample data.
- REST API for task CRUD, filtering, sorting and statistics with consistent
  JSON envelopes and structured errors.
- Server-rendered dashboard with themes, filters, summary cards and accessible
  forms.
- `/health`, `/ready` and Prometheus `/metrics` endpoints with structured JSON
  request logs.
- Read-only public demonstration mode that rejects every mutation method with
  HTTP 403 while local development retains full CRUD.
- Multi-stage non-root container, Docker Compose stack and health check.
- GitHub Actions validation pipeline, Render Blueprint (manual deployment),
  Minikube manifests, Terraform demonstration and Prometheus/Grafana stack.

## Engineering improvements in this release

- Replaced implicit cookie behaviour with explicit HttpOnly, SameSite=Lax and
  proxy-aware Secure session cookies.
- Added a same-origin check to the web redirect helper and a constant-time API
  key comparison.
- Removed an unused runtime dependency (`python-dotenv`).
- Bound all local application and monitoring ports to `127.0.0.1`; the
  container-side bind remains `0.0.0.0` for Render.
- Added CPU/memory limits to Docker Compose matching the Kubernetes limits.
- Fixed the Prometheus rule-file path so `promtool check config` works locally,
  and corrected the error-rate alert expression for low traffic.
- Added validation rules to all Terraform variables.
- Expanded CI with Gitleaks secret scanning, a CycloneDX SBOM, JUnit and
  JSON security report artifacts, SHA-pinned actions and a 90% coverage gate.
- Added architecture decision records, runbooks, an SLO demonstration document,
  a detailed security report and a re-verification report.

## Security improvements

- No default Grafana password: `monitoring/.env` must supply a generated value.
- Narrow Gitleaks allowlist for three historical documentation curl examples,
  identified by exact match patterns; no default rule disabled.
- Trivy image scan remains a HIGH/CRITICAL gate, now with a retained JSON
  report; `.gitleaks.toml` documents why the allowlist exists.
- Documented what scanning proves and what it does not: a green scan is a point
  in time result, not a guarantee of zero vulnerabilities.

## Automated test results (actually executed)

On macOS `darwin arm64`, Python 3.15.2, 2026-12-11:

```text
91 passed
TOTAL 569 statements, 22 missed, 134 branches, 16 partial, 94.6% coverage
Ruff format --check: 22 files already formatted
Ruff check: All checks passed!
pip-audit: No known vulnerabilities found
Trivy (cloudtaskops:local, arm64): exit 0, 0 HIGH/CRITICAL findings
Gitleaks (4 commits): no leaks found after the documented allowlist
Syft CycloneDX SBOM: 2799 components
promtool check config/rules: valid, 1 rule file and 4 rules
terraform fmt -check / validate: passed
```

Earlier CI runs `48745450122`, `48745924036` and `48755275521` completed
successfully before this upgrade. The upgraded workflow completed successfully
on GitHub in PR run `48832050530` and `main` runs `48832581150` and
`48833038376`; its downloaded reports recorded 91 tests with 0 failures,
0 pip-audit issues, 0 Trivy HIGH/CRITICAL findings and a CycloneDX SBOM
with 2800 components.

## Verified deployment information

- Live service: <https://cloudtaskops.onrender.com> (Render free Docker web
  service, manual deploy, `DEMO_MODE=true`).
- `GET /`, `/health`, `/ready`, `/api/tasks`, `/api/stats`, `/metrics` returned
  HTTP 200 on 2026-12-11; `POST /api/tasks` returned HTTP 403.
- Security response headers (CSP, HSTS, `nosniff`, `DENY`, `Referrer-Policy`)
  were present.
- Local Kubernetes: Minikube v1.39.0 / Kubernetes v1.37.0, one replica, pod
  ready, ClusterIP connectivity and controlled pod recovery verified.
- No AWS resources were created; no managed Kubernetes cluster and no paid
  infrastructure were provisioned.

## Known limitations

- No authentication, rate limiting, audit trail or per-user task ownership.
- SQLite is unsuitable for durable multi-user production; free-tier restarts
  reset data.
- Only `linux/arm64` was built and tested; no amd64 build evidence exists.
- Trivy warned that the Debian 13.8 OS version is no longer supported by the
  distribution, so OS vulnerability detection may be incomplete.
- CI does not deploy. Release publication, tagging and cloud changes require
  explicit approval.
- No measured customer traffic, uptime history or performance improvement is
  claimed. [docs/SLO.md](docs/SLO.md) contains proposed targets only.

## Installation

```bash
git clone https://github.com/mandalbikash52012-oss/CloudTaskOps.git
cd CloudTaskOps
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q --cov=app --cov-report=term-missing
python run.py
```

Docker and infrastructure options are documented in
[README.md](README.md) and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Reproducible artifacts

Generate the release source checksum after the final commit (do not publish a
checksum generated from an uncommitted working tree):

```bash
git archive --format=tar.gz --prefix=CloudTaskOps-v1.0.0/ v1.0.0 \
  | sha256sum
```

Generate the CycloneDX SBOM from the exact release image:

```bash
docker build -t cloudtaskops:v1.0.0 .
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$PWD/artifacts:/out" anchore/syft:latest cloudtaskops:v1.0.0 \
  -o cyclonedx-json=/out/cloudtaskops-v1.0.0.cdx.json
sha256sum artifacts/cloudtaskops-v1.0.0.cdx.json
```

A genuine SBOM was generated in this environment from the tested arm64 image
(CycloneDX 1.7, 2799 components). No release tag or archive is published yet.

## Links

- Repository: <https://github.com/mandalbikash52012-oss/CloudTaskOps>
- Live demonstration: <https://cloudtaskops.onrender.com>
- Full evidence: [FINAL_VERIFICATION_REPORT.md](FINAL_VERIFICATION_REPORT.md)
- Audit: [ENGINEERING_AUDIT.md](ENGINEERING_AUDIT.md)
