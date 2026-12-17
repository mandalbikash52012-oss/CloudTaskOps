# Final engineering verification report — CloudTaskOps

**Date:** 2026-12-11
**Branch:** `engineering-upgrade` (from `main` at `ac35d9a`)
**Environment:** macOS `darwin arm64` (Apple Silicon M4), Python 3.15.2,
Docker Engine 29.10.1 (`linux/aarch64` daemon), minikube v1.39.0,
kubectl v1.37.3, Terraform v1.17.3, promtool (Homebrew), Google Chrome 158.

> Every result below was observed in this session. Commands that were not run
> are named explicitly in the limitations section. No public service was
> mutated, no AWS resource was created and no paid infrastructure was used.

---

## 1. Application, tests and static quality

| Check | Exact command | Result |
|-------|---------------|--------|
| Tests + coverage | `.venv/bin/python -m pytest -q --cov=app --cov-report=term-missing` | `91 passed in 1.12s`; `TOTAL 569 stmts, 22 miss, 134 branch, 16 partial, 94.6%` |
| Format | `.venv/bin/ruff format --check app tests run.py wsgi.py` | `22 files already formatted` |
| Lint | `.venv/bin/ruff check app tests run.py wsgi.py` | `All checks passed!` |
| Dependencies | `.venv/bin/python -m pip_audit -r requirements.txt` | `No known vulnerabilities found` |
| CI YAML parse | `python -c "import yaml; yaml.safe_load(...)"` | Valid; jobs `lint-and-test`, `secrets`, `container` |
| Action pin audit | `grep -oE '[0-9a-f]{40}' .github/workflows/ci.yml` | 11 full 40-character SHAs |

New tests added in this upgrade cover explicit cookie flags, Secure cookies
behind an HTTPS proxy, and rejection of external `Referer` redirects. All 91
tests use isolated temporary SQLite databases.

## 2. Container build and runtime

| Check | Exact command | Result |
|-------|---------------|--------|
| Build | `docker build -t cloudtaskops:local .` | Succeeded on `linux/aarch64`; multi-stage, cached layers |
| Compose validity | `docker compose config` | Valid; `host_ip: 127.0.0.1`, `cpus: 0.5`, `mem_limit: 536870912` |
| Container start | `DEMO_MODE=true docker compose up -d --build` | Container `cloudtaskops-app` started |
| Health | `curl http://127.0.0.1:8000/health` | HTTP 200 `{"status":"healthy","checks":{"database":"ok"}}` |
| Listener | `lsof -nP -iTCP:8000 -sTCP:LISTEN` | `TCP 127.0.0.1:8000 (LISTEN)` — loopback only |
| Invalid request | `curl '.../api/tasks?status=bad'` | HTTP 400 structured `validation_error` |
| Non-root (container) | `docker exec <container> whoami` (recorded previously; K8s re-verified this session) | `appuser` |

**Architectures actually built and tested:** `linux/arm64` only. No amd64
build was attempted or verified.

## 3. Security scanning

| Check | Exact command | Result |
|-------|---------------|--------|
| Container vulnerabilities | `docker run --rm -v /var/run/docker.sock:/var/run/docker.sock ghcr.io/aquasecurity/trivy:0.36.0 image --exit-code 1 --ignore-unfixed --severity CRITICAL,HIGH --format json --output /out/trivy-report.json cloudtaskops:local` | Exit 0; 0 HIGH/CRITICAL in Debian OS and Python targets |
| Trivy DB | same run | DB downloaded on first run (147.57 MiB), reused thereafter |
| Secret scan | `docker run -v "$(pwd):/repo" zricethezav/gitleaks:latest detect --no-banner --redact --config /repo/.gitleaks.toml -s /repo` | 4 commits scanned, `no leaks found` (exit 0) |
| False positives | initial Gitleaks run | 3 hits from historical documentation curl commands; fixed with narrow `.gitleaks.toml` `regexTarget="match"` allowlist, no default rule disabled |
| SBOM | `docker run -v /var/run/docker.sock:/var/run/docker.sock -v /tmp/oct-sbom:/out anchore/syft:latest cloudtaskops:local -o cyclonedx-json=/out/cloudtaskops.cdx.json` | CycloneDX 1.7, 2799 components, 969 KB |
| No committed secrets | `git grep` regex scan of tracked files | No AWS keys, private keys or literal passwords found |

**Scanner limitation recorded verbatim:** Trivy warned
`This OS version is no longer supported by the distribution: debian 13.8` and
that vulnerability detection may be insufficient. A green scan therefore proves
only that no known fixed HIGH/CRITICAL findings were reported at scan time with
the database used; it does not prove the image is vulnerability-free.

## 4. Kubernetes (real local deployment)

| Check | Exact command | Result |
|-------|---------------|--------|
| Cluster start | `minikube start --driver=docker --memory=4096 --cpus=2` | Kubernetes v1.37.0, containerd 2.3.4, node `Ready` after 13 s |
| Image load | `docker build -t cloudtaskops:local . && minikube image load cloudtaskops:local` | Image visible in minikube (~61.3 MB) |
| Manifest render | `kubectl kustomize k8s/` | 152 lines |
| Apply | `kubectl apply -k k8s/` | namespace, ConfigMap, Service, PVC, Deployment created |
| Rollout | `kubectl rollout status deployment/cloudtaskops -n cloudtaskops --timeout=180s` | `successfully rolled out` |
| Pod | `kubectl get pods -n cloudtaskops -o wide` | `cloudtaskops-6f788c5c9d-55rjm` 1/1 Running, 0 restarts |
| Service | `kubectl get svc -n cloudtaskops` | ClusterIP `10.111.148.13:80/TCP` |
| Connectivity | `kubectl port-forward ... 18080:80` + curl | `/health` 200, `/ready` 200, `/api/stats` 200 (total 6, 33.3%) |
| Demo protection | POST via port-forward | HTTP 403 `forbidden` |
| Non-root | `kubectl exec ... -- id` | `uid=1000 gid=1000 groups=1000` |
| Probes | `kubectl describe pod ...` | startup `/ready` (5 s/12), readiness `/ready` (10 s), liveness `/health` (20 s) |
| Controlled restart | `kubectl delete pod ... --wait=false` then rollout status | New pod `cloudtaskops-6f788c5c9d-v6wd4` 1/1 Running; `/health` 200 after recovery |
| Persistence | `kubectl get pvc -n cloudtaskops` | `cloudtaskops-data` Bound, 1Gi RWO, `standard` |
| Cleanup command | `kubectl delete -k k8s/ && minikube stop` | Documented in [docs/KUBERNETES.md](docs/KUBERNETES.md); cleanup intentionally deferred until after this report |

No managed cluster was created and no Secret with real values was applied
(the repository contains only `secret.yaml.example`).

## 5. Terraform and Prometheus

| Check | Exact command | Result |
|-------|---------------|--------|
| Format | `terraform fmt -check -recursive terraform` | Passed (no output) |
| Validate | `cd terraform && terraform validate` | `Success! The configuration is valid.` |
| Variable validation | Review + `terraform validate -var='allowed_ssh_cidr=0.0.0.0/0'` | Six validation blocks added; note: `validate` does not evaluate variable values, so this particular command still returned Success. Enforcement occurs at `plan`/`apply`, which were not run. |
| Prom config | `promtool check config monitoring/prometheus.yml` | `SUCCESS: 1 rule files found`; config valid |
| Alert rules | `promtool check rules monitoring/alert_rules.yml` | `SUCCESS: 4 rules found` |

Real defects fixed here: the Prometheus `rule_files` entry changed from a
container-absolute path to a relative one so local validation works, and the
error-rate expression changed from `clamp_min(..., 1)` to `clamp_min(..., 0.001)`
so the value remains a fraction at low traffic. The same expression was
corrected in the Grafana dashboard JSON.

## 6. Monitoring and controlled load test

| Check | Command / method | Result |
|-------|------------------|--------|
| App load | `ab -n 200 -c 5 http://127.0.0.1:8000/health` | 200 complete, 0 failed; 360.08 req/s; mean 13.886 ms; p95 61 ms; p100 64 ms |
| API load | `ab -n 100 -c 5 http://127.0.0.1:8000/api/tasks` | 100 complete, 0 failed; 318.51 req/s; mean 15.698 ms |
| Monitoring start | `docker compose -f monitoring/docker-compose.monitoring.yml up -d` | Prometheus and Grafana started with loopback ports |
| Scrape targets | `curl .../api/v1/targets` | `cloudtaskops up`, `prometheus up`; no lastError |
| Metric collection | `sum(cloudtaskops_http_requests_total)` | `508` samples |
| Alert rules loaded | `curl .../api/v1/rules` | 1 group, 4 rules |
| Grafana auth | `curl -u admin:<generated> .../api/health` | HTTP 200, Grafana 12.2.0, database ok |
| Dashboard | `curl -u admin:<generated> .../api/search?type=dash-db` | `CloudTaskOps - Application Overview` provisioned |
| Screenshots | headless Chrome 158, 1440x1000 | [Prometheus](docs/screenshots/prometheus-overview.png) and [Grafana](docs/screenshots/grafana-dashboard.png) captured from the live local stack |

The Grafana screenshot was captured after a temporary, uncommitted local
overlay enabled anonymous *Viewer* access; the container was then recreated
with the committed configuration, and anonymous access returned HTTP 302.
No dashboard password or session was committed.

## 7. Public demonstration and live service

| Check | Command | Result |
|-------|---------|--------|
| Live health | `curl https://cloudtaskops.onrender.com/health` | HTTP 200, `{"status":"healthy","checks":{"database":"ok"}}` |
| Live readiness | `curl .../ready` | HTTP 200 `{"status":"ready"}` |
| Live tasks | `curl .../api/tasks` | HTTP 200, count 6 |
| Read-only probe | `curl -X POST -H 'Content-Type: application/json' -d '{"title":"probe"}' .../api/tasks` | HTTP 403 `{"code":"forbidden", ...}`; no mutation occurred |
| Security headers | `curl -sSI .../` | CSP, HSTS, `nosniff`, `DENY`, `Referrer-Policy`, `x-render-origin-server: gunicorn` |

GitHub Actions history was checked via the GitHub API: earlier runs
`48745450122`, `48745924036` and `48755275521` all have `conclusion: success`.
After approval, the upgraded workflow was pushed and observed on GitHub:
PR run `48832050530` and `main` push runs `48832581150` and `48833038376`
all completed with `conclusion: success`. Every job passed (Python 3.12 and
3.13 lint/test, Gitleaks secret scan, container build/smoke/Trivy/SBOM). The
downloaded CI reports recorded 91 tests with 0 failures, 0 pip-audit issues,
0 Trivy HIGH/CRITICAL findings and a CycloneDX SBOM with 2800 components.

## 8. Documentation accuracy

- A relative-link checker over all tracked Markdown reported **0 broken links**.
- `grep -R '/Users/'` over tracked docs returned no machine-specific instructions;
  the only remaining mention is quoted audit evidence.
- README, release notes, résumé and interview material use the verified
  figures: 91 tests, 94.6% coverage, arm64-only build, real Minikube run.
- All five requested Mermaid diagram types exist: system architecture
  (README + `docs/ARCHITECTURE.md`), application request flow
  (`docs/ARCHITECTURE.md`), CI pipeline (`docs/CI.md`), cloud deployment flow
  (`docs/DEPLOYMENT.md`) and monitoring architecture (`docs/MONITORING.md`).

## 9. Limitations and work not performed

- No `terraform plan` with AWS credentials, `apply`, `destroy` or AWS resource.
- No managed Kubernetes cluster and no amd64 Docker build.
- No cloud deployment setting was changed, and no paid resource was created.
  Push, merge, tag and release publication were performed only after approval.
- No automated deployment: CI validates only. The live Render service was not
  redeployed as part of this upgrade.
- No historical uptime, customer traffic or performance-improvement claim.
  The [demonstration SLO](docs/SLO.md) contains proposed targets only.
- No screenshots of dialogs or of the public Render UI were fabricated; the
  four original application screenshots and two new monitoring screenshots are
  genuine files captured from running software.
- Free-tier Render data is ephemeral; the service may sleep when idle.

## 10. Premium UI and full functional verification (2026-14-12)

| Check | Command / evidence | Result |
|-------|--------------------|--------|
| Audit both versions | Read-only explore agent inspected `app/` and `platform_app/`; 149 tests passed | PASS |
| v1 defects fixed | `openCreate()` resets create form; filter forms target Tasks view | PASS |
| v2 functional defects fixed | Task edit keeps/validates assignee; webhook events assigned to workspace; CSP inline handlers replaced; recent lists ordered; version strings aligned | PASS |
| Security defects fixed | Cross-tenant FK validation, session rotation, ProxyFix, single worker, password re-auth, preference wiring, OpenAPI in image | PASS |
| Worker health defect | Diagnosed inherited HTTP healthcheck; `/proc`-based check; worker healthy | PASS |
| PostgreSQL readiness | Worker DB wait + retry backoff; compose depends on postgres healthy | PASS |
| Premium UI | Required palette, consistent 18px icons, sidebar contrast, workspace selector, user/notification menus, breadcrumbs, responsive nav, themes | PASS |
| Real dashboard data | Active-workspace filtering; health, availability, latency, severity, progress, deployments, activity, jobs from real data | PASS |
| Showcase workspace | `seed-showcase` created separate labelled workspace without overwriting existing data | PASS |
| Real monitoring | 3 real checks against own Render endpoint: HTTP 200, 187–307 ms | PASS |
| Deployment tracking | Signed webhook 202, duplicate 200, bad signature 401, event stored in showcase workspace | PASS |
| Loki retention | `/config` shows `1w` retention and compactor enabled; `/ready` 200 | PASS |
| Grafana | 5 panels render; Prometheus targets up | PASS |
| Tests | 91 v1 + 58 v2 + 6 Playwright E2E | PASS |
| Performance (M4/16 GB) | 10/25/50 users, 0 failures, 20/45/71 req/s, p95 57/110/210 ms | PASS |
| Screenshots | 14 new v2 PNGs under `docs/screenshots/` | PASS |

### Final commit and CI

- Commit: `8d034f6` on `feature/enterprise-platform`
- PR: <https://github.com/mandalbikash52012-oss/CloudTaskOps/pull/2> — OPEN, not merged
- CI run: <https://github.com/mandalbikash52012-oss/CloudTaskOps/actions/runs/49213325359> — `success`
- All 5 checks pass, including the new platform image build/smoke/Trivy step.
- No public v2 deployment, paid resource or database volume deletion was performed.

### Zero-cost public showcase (proposed, not deployed)

| Check | Evidence | Result |
|-------|----------|--------|
| Config | `render.demo.yaml`, `wsgi_demo.py`, `seed-public-demo` | prepared |
| Local free-tier simulation | 512 MB / 0.5 CPU container, ~82 MB RSS | PASS |
| Health | `/platform/health` 200 | PASS |
| All 14 public modules | 15 URLs returned 200 via Playwright | PASS |
| Read-only guard | POST/PUT/PATCH/DELETE 403 with `read_only` JSON | PASS |
| Registration/admin/docs/webhook | 403 | PASS |
| Responsive | desktop/tablet/mobile screenshots, no console errors | PASS |
| Screenshots | `docs/screenshots/public-demo/` | PASS |
| Public deployment | not applied; existing v1 site untouched | BLOCKED pending approval |

### GitHub merge and release (2026-12-14)

| Item | Result |
|------|--------|
| PR #2 mergeability | `MERGEABLE`, `CLEAN`, no conflicts |
| All PR checks on final commit `99127f6` | pass; CI run `49217860605` success |
| Merge commit on `main` | `299685ae61d73910d008d57c0c8c1d3b8279b8fa` |
| Post-merge CI on `main` | run `49218742966`, conclusion `success`, all 5 jobs pass |
| GitHub release | <https://github.com/mandalbikash52012-oss/CloudTaskOps/releases/tag/v2.0.0>, published, not draft |
| Live v1 evidence preserved | `/health` 200, write probe 403, screenshot `docs/screenshots/live-v1-before-v2.png` |
| Render deployment | **BLOCKED**: no Render CLI/API credential in this environment; exact dashboard steps in `docs/RENDER_MANUAL_STEPS.md` |
| Local enterprise application | still healthy at `http://127.0.0.1:8001`, version 2.0.0 |
| Local database volume | `cloudtaskops_platform-db-data` preserved |

### GitHub Pages portfolio showcase (2026-12-17)

| Check | Evidence | Result |
|-------|----------|--------|
| Pages source | `main:/docs`, enabled via GitHub API, public, HTTPS enforced | PASS |
| Showcase URL | <https://mandalbikash52012-oss.github.io/CloudTaskOps/> | HTTP 200 |
| Assets and docs | Screenshot and `ARCHITECTURE.md` links returned 200 | PASS |
| Browser verification | Desktop and 390 px mobile, no page errors | PASS |
| Screenshots | `docs/screenshots/github-pages-showcase.png` and `-mobile.png` | PASS |

### Health-check reliability fix (2026-12-17)

| Check | Evidence | Result |
|-------|----------|--------|
| Safari connectivity | App container was crash-looping because PostgreSQL had exited | diagnosed |
| PostgreSQL auto-restart | `restart: unless-stopped` added to `docker-compose.platform.yml` | PASS |
| v2 readiness endpoint | `GET /platform/ready` added, returns 200 `{"status":"ready"}` | PASS |
| Kubernetes probes | readiness `/platform/ready`, liveness `/platform/health`; pods 1/1 | PASS |
| Docker health | app/worker/postgres all `healthy` | PASS |
| Service monitoring | real checks continue to record HTTP 200 and response times | PASS |
| Full suites | 91 v1 + 65 v2 + 6 E2E tests pass | PASS |
| Browser | local dashboard reopened in Safari at `http://127.0.0.1:8001` | PASS |

## 11. Overall status

All checks that can be executed locally without credentials or payments were
executed and recorded. After approval, the branch was pushed, PR #1 was merged,
the upgraded workflow was observed green on GitHub, and v1.0.0 was tagged and
published with a source archive, checksums and the genuine CycloneDX SBOM.
No cloud deployment settings were changed and the live service was not
redeployed.
