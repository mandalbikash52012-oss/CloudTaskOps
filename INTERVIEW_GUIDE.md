# Interview Guide — CloudTaskOps

**For:** Bikash Mandal · Cloud / DevOps / SRE / Platform / Software Engineering internships
**Including:** KubeNine DevOps Engineer Internship preparation
**Evidence:** [`FINAL_VERIFICATION_REPORT.md`](FINAL_VERIFICATION_REPORT.md) and
[`ENGINEERING_AUDIT.md`](ENGINEERING_AUDIT.md)

> How to use this file: read one section a day, say the answers out loud, then
> test yourself by covering the answer. Never memorise a sentence you cannot
> explain in your own words. Every answer below is written in simple English.
> This is a self-directed learning portfolio project, not production work owned
> by an employer. Say that plainly when asked.

**Numbers to remember (all verified on 2026-12-11):**

| Item | Verified value |
|------|----------------|
| Local tests | 91 passed, 94.6% branch coverage, Python 3.15.2 on macOS arm64 |
| Lint / format | Ruff format + lint clean |
| Dependency audit | pip-audit clean |
| Image scan | Trivy 0.36.0, exit 0, 0 HIGH/CRITICAL (documented Debian-support warning) |
| Secret scan | gitleaks 0 leaks (narrow allowlist for documentation curl examples) |
| SBOM | Syft/CycloneDX, 2799 components |
| Config checks | `promtool` config + rules valid; `terraform fmt` + `validate` pass |
| Docker | Built and smoke-tested on `linux/arm64` **only**; amd64 not built or tested |
| CI | Three jobs; actions pinned to full SHAs; `contents: read`; 90% coverage gate |
| Green GitHub runs | `48745450122`, `48745924036`, `48755275521` |
| First CI run | `48743462559` failed at Trivy; fixed in the image |
| Local Kubernetes | minikube v1.39.0, Kubernetes v1.37.0, pod 1/1 Running, 0 restarts |
| Live demo | Render free tier, read-only, verified 2026-12-11 |

---

## A. 30-second self-introduction

> "My name is Bikash Mandal. I am a final-year B.Tech Computer Science student
> specialising in Artificial Intelligence and Machine Learning at Sri
> Venkateswara College of Engineering and Technology. I am building my
> foundation in cloud and DevOps, and I built a self-directed project called
> CloudTaskOps: a Flask task manager with a REST API, SQLite, a Docker image, a
> GitHub Actions pipeline, Prometheus monitoring and optional Kubernetes and
> Terraform demonstrations. I verified 91 tests with 94.6% branch coverage,
> deployed the image on a local minikube cluster and on a read-only Render demo,
> and learned to troubleshoot real CI and deployment failures. I am now looking
> for an internship where I can learn from a real team and contribute to real
> infrastructure."

Tip: keep it to 4–5 sentences. Smile. Stop talking when you reach the last line.

## B. Two-minute project explanation

> "CloudTaskOps is a task manager I built to connect the tools I was learning
> into one working system. At the core is a Flask application factory. A
> request goes through middleware that sets security headers, checks CSRF on
> web forms, enforces the optional API key on `/api`, and measures duration.
> Web and API routes call a TaskService that validates input and applies
> business rules; the service calls a TaskRepository that is the only place
> building SQL. All values are bound parameters, and updates use a whitelist of
> editable columns. Errors are centralised into structured JSON responses, and
> logs are one JSON object per line.
>
> I verified the app with 91 automated tests and 94.6% branch coverage using a
> temporary database per test. It ships in a multi-stage Docker image that runs
> as a non-root `appuser`, with a health check and loopback-only local ports.
> The GitHub Actions workflow has three jobs: a Python 3.12/3.13 lint and test
> matrix with a 90% coverage gate, a gitleaks secret scan, and a container job
> that builds, smoke-tests, scans with Trivy and generates a CycloneDX SBOM.
> It validates code but never deploys.
>
> For monitoring, Prometheus scrapes `/metrics`; I use one Gunicorn worker with
> four threads because metrics live in-process. I also deployed the image for
> real on minikube with one replica, startup/readiness/liveness probes, a
> non-root security context and a PVC; the pod reached 1/1 Running with zero
> restarts and recovered after I deleted it. A free Render service runs in
> read-only demo mode: health, readiness and `/api/tasks` return 200, mutations
> return 403. Terraform and the Prometheus rules were validated but never
> applied to paid infrastructure. PostgreSQL, authentication and automated
> deployment are future work."

## C. Five-minute technical demonstration

Run from a fresh clone. Use two terminals: one for the server, one for commands.

1. **0:00–0:30** — Show [`README.md`](README.md) and the Mermaid architecture
   diagram. Say: "Browser → Gunicorn → Flask app factory → middleware → web/API
   routes → TaskService → TaskRepository → SQLite."

2. **0:30–1:30** — Start the app and show the dashboard:

   ```bash
   git clone https://github.com/mandalbikash52012-oss/CloudTaskOps.git
   cd CloudTaskOps
   python3 -m venv .venv && source .venv/bin/activate
   python -m pip install -r requirements.txt -r requirements-dev.txt
   python run.py
   ```

   Expected: `http://127.0.0.1:5000` (loopback only). Point out the summary
   cards, progress bar, theme toggle and labelled sample tasks.

3. **1:30–2:30** — Create a task through the form; show the success toast. Edit
   it, mark it complete, then delete it with the confirmation dialog. Mention
   CSRF tokens on every form.

4. **2:30–3:30** — In terminal 2:

   ```bash
   curl -s http://127.0.0.1:5000/health
   curl -s http://127.0.0.1:5000/ready
   curl -s http://127.0.0.1:5000/api/tasks | python3 -m json.tool
   curl -s -o /dev/null -w '%{http_code}\n' -X POST \
     -H 'Content-Type: application/json' \
     -d '{"title":"Demo task","priority":"urgent"}' \
     http://127.0.0.1:5000/api/tasks
   ```

   Expected: 200 for reads, 400 with a structured validation error for the
   invalid priority. Explain the status codes and the JSON-only rule (415 for
   form bodies).

5. **3:30–4:15** — Show `/health`, `/ready` and the first lines of `/metrics`.
   Point out `cloudtaskops_http_requests_total`. Explain that probes and
   Prometheus use these endpoints, and that one worker with four threads keeps
   in-process metrics consistent.

6. **4:15–5:00** — Run `python -m pytest -q --cov=app` and show 91 passed /
   94.6%. Then show the non-root `USER appuser` in [`Dockerfile`](Dockerfile)
   and the three job names in
   [`.github/workflows/ci.yml`](.github/workflows/ci.yml). Finish with the live
   read-only demo: mutations return 403.

Practise this until you can do it without looking at notes.

---

## D. Questions and answers

### Project architecture (1–3)

**1. What does CloudTaskOps do?**
It is a task manager with a dashboard and REST API. Users can create, view,
edit, delete and complete tasks, set priority and deadlines, and see statistics
like completion rate. Around that app I demonstrated testing, containers,
CI/CD, monitoring, Kubernetes and Terraform.

**2. Explain the layers of your application.**
Routes handle HTTP. `TaskService` validates input and applies business rules.
`TaskRepository` is the only place that builds SQL. `app/db/database.py` manages
connections and schema. A change in HTTP handling does not require changing SQL.

**3. Why did you use an application factory?**
`create_app()` builds a fresh Flask instance with a given configuration. Tests
pass a temporary database and disable CSRF; production uses environment
variables. The factory also wraps the WSGI app in `ProxyFix` so HTTPS behind
Render's reverse proxy is detected correctly. It avoids global shared state.

### Python and Flask (4–8)

**4. Why Flask instead of Django?**
Flask is lightweight and explicit, so I could see exactly how a request flows.
Django gives more features automatically but hides more of the HTTP layer. For
a learning project, visibility was more valuable.

**5. What is a blueprint?**
A collection of routes registered on an app. I have three: `web` for HTML,
`api` for JSON, and `system` for health, readiness and metrics.

**6. What is `g` in Flask?**
A request-local object. I store the SQLite connection in `g.db` so functions in
one request share it, and close it in `teardown_appcontext`.

**7. What is a context processor?**
It injects variables into every template. I use it to make the CSRF token and
the `read_only` flag available in all templates without passing them from every
route.

**8. Why type hints and docstrings?**
Type hints make the expected data shape clear and help editors catch mistakes.
Docstrings explain purpose so a new reader (including me in six months) can
understand the code quickly.

### REST APIs (9–13)

**9. What makes an API RESTful?**
Resources are addressed by URLs (`/api/tasks/7`) and methods express the
action: GET reads, POST creates, PUT updates, DELETE removes. Responses use
standard status codes and JSON.

**10. Difference between POST and PUT here?**
POST creates a task and returns 201 with a `Location` header. PUT updates an
existing task and returns 200. PUT is a partial update: omitted fields keep
their old values.

**11. What is a consistent response envelope?**
Success uses `{"success": true, "data": ...}`; errors use
`{"success": false, "error": {"code", "message", "details"}}`. Clients can
handle responses predictably.

**12. What does HTTP 415 mean and why use it?**
Unsupported Media Type. The API accepts JSON bodies only, so a form-encoded
request gets 415. This also blocks simple cross-site form CSRF.

**13. How do you document an API?**
[`docs/API.md`](docs/API.md) has curl examples and
[`docs/openapi.yaml`](docs/openapi.yaml) is an OpenAPI 3.0 specification that
tools can import.

### Databases (14–17)

**14. Why parameterised queries prevent SQL injection?**
With `WHERE id = ?` and a separate value list, the driver sends SQL and data
separately. The database never treats user input as SQL code. A search for
`' OR 1=1 --` becomes literal text. For dynamic parts I use whitelists, not
string interpolation of user input.

**15. Why SQLite for this project?**
No server, works on macOS and Linux, and it is in the standard library. Good
for a single-replica demo; not suitable for multiple writers or durable
free-tier storage.

**16. How do you prevent duplicate sample data?**
`CREATE TABLE IF NOT EXISTS` plus a `COUNT(*)` check. Seed rows are inserted
only when the table is empty, so every start is safe.

**17. How would you move to PostgreSQL?**
Keep the service layer, replace the repository driver with `psycopg`, read
`DATABASE_URL`, and run migrations explicitly. The SQL is isolated in one file.

### Linux commands (18–20)

**18. How do you find what is using a port?**
`lsof -i :5000` (or `ss -lntp` on Linux). Stop the process or choose another
port with an environment variable.

**19. How do you read container logs?**
`docker logs -f cloudtaskops-app` streams stdout. Logs are one JSON object per
line, so I can search for `status` or `error_type`.

**20. What do `grep`, `tail` and `chmod` do?**
`grep` filters lines, `tail -f` follows new lines, `chmod` changes permissions.
I use them constantly when debugging.

### Networking (21–23)

**21. What happens when you type a URL?**
DNS resolves the host, a TCP connection (and TLS for HTTPS) is created, an HTTP
request is sent, and the server responds. On Render the proxy terminates TLS
and forwards HTTP to the container; `ProxyFix` makes `request.is_secure`
accurate.

**22. What is localhost and what is 0.0.0.0?**
`127.0.0.1` means "this machine only". `0.0.0.0` means "all interfaces", which
a container needs to be reachable. The *host-side* Compose publish is
`127.0.0.1:8000:8000` so the demo is not exposed on the LAN; the *container-side*
Gunicorn bind stays `0.0.0.0`.

**23. What is a health check?**
A request to a special endpoint proving the app is alive. `/health` checks the
database and returns 503 if it is unreachable; Kubernetes uses `/health` for
liveness and `/ready` for readiness, and Docker/Render use `/health`.

### Docker (24–28)

**24. Why a multi-stage build?**
The builder installs a virtual environment; the runtime stage copies only that
environment and the source. No pip cache or build tools remain, so the image
is smaller and has fewer vulnerabilities.

**25. Why run as non-root?**
If the app is exploited, the attacker gets `appuser` permissions, not root. The
Dockerfile creates `appgroup`/`appuser` and switches with `USER appuser`. In
Kubernetes the pod ran as uid 1000 (verified with `kubectl exec ... id`).

**26. How is data persisted?**
Compose mounts the named volume `task-data` at `/app/instance`, where SQLite
lives. Kubernetes uses a PVC on the same path. It also sets `cpus: "0.50"` and
`mem_limit: 512m` to match the Kubernetes limits.

**27. How do ARM64 and AMD64 both work?**
I need to be precise: I built and smoke-tested on `linux/arm64` only. The base
image tags are multi-architecture, but `linux/amd64` was **not** built or tested
in this session, so I do not claim it was verified.

**28. What is a Docker health check?**
A command run periodically inside the container. Mine uses Python's
`urllib.request` to call `/health`; after a start period the container is marked
`healthy`. No curl is needed in the slim image.

### Kubernetes (29–33)

**29. What is a Deployment and what is a Service?**
A Deployment describes desired pods (image, count, resources). A Service gives
them a stable IP and DNS name because pod IPs change.

**30. What are liveness and readiness probes?**
Liveness asks "is this container stuck?" — failure restarts it. Readiness asks
"can it serve traffic?" — failure removes the pod from Service endpoints. I
also use a `startupProbe` on `/ready` for slow starts.

**31. Why only one replica?**
SQLite is a single file on a `ReadWriteOnce` PVC. Two replicas on different
nodes could not share it safely. Scaling needs a networked database.

**32. What does `securityContext` do here?**
Pod level: `runAsNonRoot`, `runAsUser: 1000`, `runAsGroup: 1000`, `fsGroup:
1000`. Container level: `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem:
true`, `capabilities.drop: [ALL]`, plus a writable `emptyDir` for `/tmp`.

**33. How do you troubleshoot a pod?**
`kubectl get pods -n cloudtaskops`, `kubectl describe pod <name>` for events,
then `kubectl logs <name> --tail=100`. Common causes are a missing image, a bad
env var or a failing probe.

### Git and GitHub (34–35)

**34. What does a good commit message look like?**
Short, imperative and specific: `feat: add deadline filter to task list`. One
logical change per commit. I do not fabricate history.

**35. How do you keep secrets out of Git?**
`.gitignore` excludes `.env`, database files and secrets; `.env.example`
documents names with safe placeholders. I also run gitleaks in CI. Its config
[`.gitleaks.toml`](.gitleaks.toml) keeps the default rules and adds a **narrow**
allowlist only for exact documentation curl examples that the "curl auth"
heuristic mistakes for credentials — no real secret is ignored.

### GitHub Actions and CI/CD (36–38)

**36. What does your pipeline do?**
Three jobs: (1) a Python 3.12/3.13 lint+test matrix — Ruff format/lint, pytest
with a **90%** coverage gate, pip-audit, and uploaded reports; (2) a gitleaks
secret scan over full history; (3) a container job that builds the image, runs
a smoke test (`/health`, `/ready`, `/api/stats`, `whoami`), scans with Trivy
(HIGH/CRITICAL gate) and generates a CycloneDX SBOM. See
[`ci.yml`](.github/workflows/ci.yml).

**37. Why least-privilege permissions?**
The workflow declares `permissions: contents: read`. If the token is
compromised, it cannot write to the repository or publish packages. Actions are
pinned to full commit SHAs, not floating tags.

**38. Why is there no deploy step?**
Deployment must be an explicit human decision with proper credentials. CI
validates only. [`render.yaml`](render.yaml) sets `autoDeployTrigger: "off"`.

### Terraform (39–40)

**39. Explain `init`, `validate`, `plan`, `apply`, `destroy`.**
`init` downloads providers; `validate` checks configuration syntax and
constraints; `plan` shows predicted changes; `apply` creates them; `destroy`
removes them. Only `apply` and `destroy` change real infrastructure.

**40. Is your Terraform actually deployed?**
No. It is a demonstration. `terraform fmt -check -recursive` and
`terraform validate` passed. I added `validation` blocks to
[`variables.tf`](terraform/variables.tf) (valid region/name/instance format,
CIDRs that reject `0.0.0.0/0`, and ports 1–65535). I never supplied AWS
credentials or ran `apply`. See [`docs/TERRAFORM.md`](docs/TERRAFORM.md).

### AWS fundamentals (41–42)

**41. What does your Terraform create?**
A VPC, a public subnet, an internet gateway, a route table, a security group
with restricted SSH and app ports, and one EC2 instance using Amazon Linux
2023.

**42. What is a security group?**
An instance-level virtual firewall. Mine allows SSH only from one administrator
CIDR and the app port only from an approved CIDR, with open egress for package
updates. The defaults are documentation placeholders (`203.0.113.10/32`), not
real addresses.

### Monitoring (43–45)

**43. Which metrics do you expose?**
`cloudtaskops_http_requests_total` (labels: method, endpoint, status),
`cloudtaskops_http_request_duration_seconds` (method, endpoint),
`cloudtaskops_http_errors_total` (method, endpoint, status) and
`cloudtaskops_uptime_seconds`, plus default Python/process metrics. Labels use
`request.endpoint`, not the raw URL, so cardinality stays bounded. See
[`app/metrics.py`](app/metrics.py).

**44. What is `rate()` in PromQL and why does it need time?**
`rate()` computes the per-second change over a window such as `[5m]`. It needs
at least two samples, so panels are empty for the first minutes after startup.

**45. What is in your Grafana dashboard?**
Panels for error rate, uptime, requests per second by status, p95 latency and
requests by endpoint, auto-provisioned from JSON. The monitoring stack binds
`127.0.0.1:9090` and `127.0.0.1:3000`, and Grafana has **no default
`admin/admin`**: a generated password is required in `monitoring/.env` (see
[`monitoring/.env.example`](monitoring/.env.example)). See
[`docs/MONITORING.md`](docs/MONITORING.md).

### Security (46–47)

**46. Name five security controls in the project.**
Parameterised SQL plus a column whitelist; server-side validation with
field-level errors; Jinja autoescaping and a strict CSP; per-session CSRF tokens
and an optional API key compared with `secrets.compare_digest`; explicit secure
cookie flags, a same-origin redirect helper, secure headers, a 1 MiB request
limit, non-root containers and dependency/image scanning.

**47. Why is the default secret key a problem?**
It is public in the source (`dev-only-insecure-secret-change-me`), so anyone
could forge session cookies. The factory logs a warning when it is used outside
debug/testing. Render generates a real `SECRET_KEY` via `generateValue: true`.
Set a random key before any shared deployment.

### Cloud deployment (48)

**48. Why might your data disappear on Render free tier?**
Free services have an ephemeral filesystem and spin down after inactivity; any
file, including SQLite's database file, is lost on restart or redeploy. A
managed database such as PostgreSQL is the durable solution. The live service
<https://cloudtaskops.onrender.com> was verified on 2026-12-11: `/health`,
`/ready` and `/api/tasks` returned 200, mutations returned 403, and security
headers (CSP, HSTS, `nosniff`, `DENY`, `Referrer-Policy`) were present. It runs
with `DEMO_MODE=true`; local development keeps full CRUD. See
[`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).

### Troubleshooting (49–50)

**49. A container starts and immediately exits. What do you do?**
Run `docker logs <container>` first. Look for Python exceptions, missing or
malformed environment variables, or a port bind error. Then reproduce with a
simpler command and change only one thing.

**50. `/health` returns 503. What do you check?**
Verify `/health` returns 200 locally, then check that the database path is
writable inside the container, check port mapping, and read structured logs for
`health_check_failed`.

### Data layer and structured errors (51–56)

**51. Why split service and repository?**
The service owns rules ("does this task exist?", "is the input valid?") and the
repository owns SQL. It makes tests easy — I can pass a fake repository — and
means a database change stays in one file.

**52. How do you keep dynamic SQL safe?**
Sort orders come from a fixed `SORT_CLAUSES` dictionary and updatable columns
from an `EDITABLE_COLUMNS` set in
[`app/models/task.py`](app/models/task.py). User values are always `?` bound
parameters, never pasted into the SQL string.

**53. What does validation check?**
[`app/services/validation.py`](app/services/validation.py) trims strings,
enforces title ≤ 120 and description ≤ 1000 characters, restricts priority to
low/medium/high, parses booleans from JSON or HTML form strings, checks
`YYYY-MM-DD` dates with `date.fromisoformat`, and whitelists filter values.
Failures carry a per-field `details` dictionary.

**54. How do structured errors work?**
`AppError` subclasses map to 400/403/404/415, `HTTPException` is translated,
and unexpected exceptions are logged with `error_type` and returned as a safe
500. Browsers get an HTML error page; API and JSON requests get the consistent
JSON envelope. See [`app/errors.py`](app/errors.py).

**55. How are logs structured?**
One JSON object per line, with fields such as `method`, `path`, `endpoint`,
`status`, `duration_ms` and, on failures, `error_type`. This makes logs easy to
search and ingest.

**56. How do you isolate tests from the real database?**
The application factory accepts overrides such as `{"TESTING": True,
"CSRF_ENABLED": False, "DATABASE_PATH": <temp file>}`. Each test uses a fresh
temporary database, so tests never touch development data.

### Security middleware (57–65)

**57. What does ProxyFix do and why pair it with secure cookies?**
[`app/__init__.py`](app/__init__.py) wraps the app in `ProxyFix(x_for=1,
x_proto=1, x_host=1, x_port=1)` so it trusts Render's proxy headers and
`request.is_secure` is correct. The middleware then sets `SESSION_COOKIE_SECURE`
from that value (unless explicitly overridden), so the cookie is `Secure` on
HTTPS but not on plain local HTTP. Cookies also set `HttpOnly` and
`SameSite=Lax`. See [`app/config.py`](app/config.py) and
[`app/middleware.py`](app/middleware.py).

**58. How is CSRF implemented?**
A per-session random token is created on first use, exposed to templates by the
context processor, and checked on every state-changing web form via the hidden
field or `X-CSRF-Token`. Comparison uses `secrets.compare_digest`.

**59. Why are JSON API calls exempt from CSRF?**
A browser cannot forge a cross-origin JSON request without a CORS preflight,
and API mutations additionally require the JSON content type and the optional
API key. That is a defensible control for this demo; a production app with
cookie-authenticated APIs would need stricter CSRF handling.

**60. How is the API key checked?**
`before_request` reads `X-API-Key` for `/api` paths and compares it with
`secrets.compare_digest`. `/health` and `/ready` stay public so monitoring does
not need the key. Demo-mode rejection happens *before* this check.

**61. How is demo mode enforced?**
One guard in `before_request` returns HTTP 403 for POST/PUT/PATCH/DELETE when
`DEMO_MODE=true`. Because it runs before API-key and CSRF checks, it covers
every web form and API route uniformly. Mutation controls are hidden in the UI,
and tests prove all mutation routes return 403, including with an API key.

**62. What is the same-origin redirect helper?**
`_safe_redirect_url()` in
[`app/web/routes.py`](app/web/routes.py) only follows `Referer` when its scheme
and host match the current request; otherwise it falls back to the task list.
This closes an open-redirect path after the "complete" form.

**63. What security headers are set?**
Strict CSP (`default-src 'self'`, `frame-ancestors 'none'`, `form-action
'self'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
`Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, plus
HSTS only on HTTPS requests.

**64. How did you remove gitleaks false positives?**
CI found documentation curl examples that matched the "curl auth" heuristic. I
added a narrow allowlist in [`.gitleaks.toml`](.gitleaks.toml) with exact
patterns (`YOUR_TOKEN`, `$API_KEY`, `REDACTED`, `$GRAFANA_ADMIN_USER`), kept the
default rule set, and confirmed **0 leaks**. No real credential is ignored.

**65. Why a generated Grafana password and loopback ports?**
The monitoring stack used to ship `admin/admin` on `0.0.0.0`. Now
`GF_SECURITY_ADMIN_PASSWORD` is required from an untracked `monitoring/.env`,
and Prometheus (`:9090`) and Grafana (`:3000`) publish only on `127.0.0.1`.

### Container and CI supply chain (66–73)

**66. Walk me through the Dockerfile.**
Stage 1 (`python:3.12-slim`) creates `/opt/venv`, installs pinned requirements,
and deletes pip's stale `bom.cdx.json`. Stage 2 patches OS packages, removes
the base image's unused `setuptools`, creates `appuser`, copies only the venv
and source, sets `USER appuser`, declares a `urllib`-based `HEALTHCHECK`, and
starts Gunicorn with `--workers 1 --threads 4`.

**67. Why loopback-only Compose ports and resource limits?**
[`docker-compose.yml`](docker-compose.yml) publishes `127.0.0.1:8000:8000` so
the mutable demo is not reachable from the LAN. `cpus: "0.50"` and `mem_limit:
512m` mirror the Kubernetes requests/limits so both demos behave under the same
envelope. The container still binds `0.0.0.0` internally.

**68. How is the health check implemented without curl?**
`python -c "import urllib.request, ..."` opens `/health` on `$PORT` and exits
non-zero unless the status is 200. Slim images have no curl, so this avoids
adding a package.

**69. What was the Trivy false-positive incident?**
The first CI run (`48743462559`) failed: Trivy reported HIGH findings in Debian
OS packages (glibc, OpenSSL, zstd) and one for `setuptools`. I patched the base
image with `apt-get upgrade`, uninstalled the base image's unused `setuptools`,
and traced the remaining finding to a stale `bom.cdx.json` shipped by pip
(`AnalyzedBy: sbom` in the JSON report) that listed setuptools even though it
was not installed. After removing that file, Trivy exited 0 with 0
HIGH/CRITICAL findings.

**70. Why not just add an ignore rule?**
An ignore rule would hide the finding without fixing the cause. I removed the
stale metadata so Trivy scans only real packages, and kept the gate active with
`exit-code: 1`. A documented Debian-support warning remains and is reported
honestly.

**71. What gates were added in the upgrade?**
A gitleaks job, a CycloneDX SBOM step, JUnit/JSON/coverage artifacts, a 90%
coverage gate, and pinned action SHAs. The Trivy and pip-audit reports are
uploaded for review. CI still never publishes or deploys.

**72. Why pin actions to full SHAs?**
Tags can be moved; a full commit SHA is immutable. Pinning reduces supply-chain
risk and makes builds reproducible. The workflow also declares `contents: read`.

**73. What does the SBOM prove and what does it not?**
A locally generated Syft SBOM listed 2799 components and CI generates a
CycloneDX SBOM. It is an inventory of what is in the image — useful for
audit — but it does not prove the absence of all vulnerabilities; Trivy and
pip-audit cover that, within their own limits.

### Kubernetes, really deployed (74–81)

**74. How did you actually deploy to Kubernetes?**
I started `minikube start --driver=docker` (minikube v1.39.0, Kubernetes
v1.37.0), built the image, ran `minikube image load cloudtaskops:local`, then
`kubectl apply -k k8s/`. That created the namespace, ConfigMap, PVC, Deployment
and Service. Rollout succeeded and the pod reached 1/1 Running with 0 restarts.

**75. What did you verify inside the cluster?**
`kubectl port-forward -n cloudtaskops svc/cloudtaskops 8080:80`, then
`/health`, `/ready` and `/api/stats` returned 200; a demo-mode POST returned
403. `kubectl exec ... id` showed uid 1000 (non-root).

**76. How do the probes behave here?**
`startupProbe` and `readinessProbe` hit `/ready`; `livenessProbe` hits
`/health`. The startup probe gives a slow first start up to 12 failures at 5s
intervals before the other probes take over.

**77. Why a PVC and one replica?**
The SQLite file lives on a `ReadWriteOnce` PVC mounted at `/app/instance`. One
replica avoids concurrent writers on a file that only one node can mount
read-write. A `tmp` `emptyDir` provides a writable `/tmp` under the read-only
root filesystem.

**78. How did you verify recovery?**
I deleted the pod on purpose, watched the Deployment recreate it, confirmed it
returned to 1/1 Running with 0 restarts, and confirmed the PVC stayed `Bound`
so the data was not lost. See [`docs/KUBERNETES.md`](docs/KUBERNETES.md).

**79. How did you reach the Service?**
ClusterIP services are not exposed externally by default. `kubectl port-forward
svc/cloudtaskops 8080:80` tunnels a local port to the Service, which routes to
the ready pod.

**80. What security context actually ran?**
Non-root uid/gid 1000, no privilege escalation, read-only root filesystem, all
capabilities dropped, with CPU/memory requests and limits. No managed cloud
cluster was used.

**81. What was not tested in Kubernetes?**
Multi-replica scaling, a managed cluster, Ingress, and `linux/amd64` images.
I say "I used minikube locally" rather than implying production cluster
experience.

### Terraform and PromQL details (82–88)

**82. What validation did you add to Terraform variables?**
Region, project name and instance type must match expected formats; both CIDR
variables must be valid and cannot be `0.0.0.0/0`; `app_port` must be 1–65535.
`key_pair_name` has no default so it must be supplied deliberately.

**83. What are the limits of that validation?**
Validation checks values before planning; it does not check that an AMI exists,
that credentials are correct, or that resources are affordable. I only ran
`fmt` and `validate` — no `plan` with credentials, `apply` or `destroy`.

**84. How is the error-rate alert expression corrected?**
It used `clamp_min(..., 1)`, which forced the denominator to 1 below 1 request
per second and turned a ratio into an absolute count. It now uses
`clamp_min(..., 0.001)` so the expression stays a fraction and the 5% threshold
is meaningful at low traffic. See
[`monitoring/alert_rules.yml`](monitoring/alert_rules.yml).

**85. Why was the Prometheus rule path changed?**
The absolute container path `/etc/prometheus/alert_rules.yml` made
`promtool check config` fail locally. Using the relative `alert_rules.yml`
resolves correctly inside the container and locally, and both config and rules
now validate. See [`monitoring/prometheus.yml`](monitoring/prometheus.yml).

**86. Why bounded metric labels matter?**
Labels use `request.endpoint` and numeric status codes, not full URLs or user
input. Unbounded label values create a new time series per unique value and can
exhaust Prometheus memory.

**87. Why one Gunicorn worker?**
With two workers, in-process counters were split across processes and a scrape
could show no series. One worker with four threads keeps metrics consistent
without `PROMETHEUS_MULTIPROC_DIR`. Multiple workers are future work.

**88. What do the four alerts mean?**
`InstanceDown` (`up == 0` for 1m), `HighErrorRate` (>5% errors over 5m for 2m),
`HighLatency` (p95 > 0.5s for 2m) and `RecentlyRestarted` (uptime < 60s). They
are learning rules and send no notifications.

### Cloud deployment and rollback (89–92)

**89. How did you deploy to Render and what did you verify?**
I connected the GitHub repository as a free Docker web service using
[`render.yaml`](render.yaml), with `healthCheckPath: /health`,
`autoDeployTrigger: off` and a generated `SECRET_KEY`. Live curl checks on
2026-12-11 showed `/health`, `/ready` and `/api/tasks` at 200, mutations at 403,
and the expected security headers.

**90. How would you roll back a bad Render deploy?**
Because auto-deploy is off, a deploy is a manual action: I would go to the
Render dashboard, redeploy a previous known-good commit, then re-run the same
curl checks (`/health`, `/ready`, `/api/tasks`, a mutation expecting 403) and
check logs. I would expect sample data to be regenerated because the free-tier
filesystem is ephemeral. I have not performed a real rollback, so I describe
this as the procedure I would follow, not something I claim to have done.

**91. Why a read-only demo instead of login?**
Authentication was out of scope. A server-side `DEMO_MODE` flag blocks all
mutation methods in one place, before CSRF and API-key checks, which is a
simple and honest control for public sample data. A writable service would need
real access control.

**92. What are the free-tier limits?**
Idle spin-down (the first request after idle can take about a minute), a
monthly free-hour allowance, ephemeral storage and loss of SQLite data on
restart/redeploy. No payment information was entered and no paid resources were
created.

### AI-assisted development (93–98)

**93. Did AI write this code?**
Say: "AI assisted me as a learning tool — it helped draft and explain code.
I directed the work, reviewed every line, ran the tests and commands, fixed
failures, built the container and verified each result myself. I do not claim I
wrote everything unaided." That is accurate and confident.

**94. How do you know you understand it?**
"I can open any file and explain it. For example I fixed the web routes to
return a real 404, switched to one Gunicorn worker so metrics are consistent,
added a same-origin redirect check, corrected the low-traffic error-rate
expression and traced the Trivy finding to a stale SBOM." Give a concrete
change, not a vague claim.

**95. What did you fix yourself?**
Name real fixes: the Trivy stale-SBOM false positive, the demo-mode write gap,
a schema test that needed `init_db()`, the web form 302-instead-of-404 bug, the
multi-worker metrics issue, cookie flags, the open-redirect helper, the
gitleaks allowlist, the Prometheus rule path and the alert expression. All are
recorded in [`FINAL_VERIFICATION_REPORT.md`](FINAL_VERIFICATION_REPORT.md) and
[`ENGINEERING_AUDIT.md`](ENGINEERING_AUDIT.md).

**96. How do you avoid blindly trusting generated code?**
"I read it, run it, read the docs, run the tests and scanners, and never claim a
result I have not observed. I keep a written verification report with the exact
commands."

**97. What would you change if you rewrote it?**
"Add PostgreSQL behind the repository interface, real authentication and
per-user tasks, rate limiting, Alembic migrations, multiprocess metrics, and a
manually approved deployment workflow."

**98. How do you describe your own contribution in one sentence?**
"I designed and verified a self-directed portfolio project end to end; AI
helped with drafting, and my contribution was the decisions, reviews, tests,
troubleshooting and understanding."

---

## E. Common HR interview questions

- **"Tell me about yourself."** Use the 30-second introduction. Do not list
  every technology; give the arc: student → project → internship goal.
- **"Why should we hire a beginner?"** Be honest: "I may not have production
  experience, but I built and tested an end-to-end system, document what I do,
  and learn quickly from feedback."
- **"What is your greatest weakness?"** Pick something real and fixed: "I used
  to put everything in one file. This project taught me to separate routes,
  services and repositories."
- **"Where do you see yourself in a year?"** "Working as a DevOps or platform
  engineer on a team, owning small pieces of infrastructure and gradually
  taking on more responsibility."
- **"Are you comfortable with on-call/rotations?"** Say you understand the
  responsibility and want to learn good incident practice.
- **"Did you use AI to build this?"** Use answer 93. Be direct; do not deny it.
- **"Do you have any questions?"** Ask: "How do you onboard interns?" and
  "What does a typical first-month project look like?"

## F. Practical troubleshooting scenarios (say your steps out loud)

1. **CI fails only on Python 3.13 but passes on 3.12.** Reproduce with 3.13 if
   available, read the failure, check pinned dependency compatibility, fix the
   code rather than weakening the test.
2. **Prometheus target is DOWN.** Check `curl 127.0.0.1:9090/api/v1/targets`,
   read `lastError`, confirm the app is reachable and that
   `extra_hosts: host.docker.internal:host-gateway` exists on Linux.
3. **Every form POST returns 403.** First check demo mode: on the public demo
   that is correct. Locally, reload the page, check the hidden CSRF field and
   keep a stable `SECRET_KEY`.
4. **`terraform plan` wants to recreate the instance.** Never apply blindly;
   read the diff, find the attribute forcing replacement and confirm with a
   teammate. In this project no `apply` was ever run.
5. **A user reports "the app is slow".** Look at the latency histogram and
   `duration_ms` in logs, then measure the database query. Do not guess.
6. **Grafana login with `admin/admin` fails.** That is intentional. Generate a
   password into `monitoring/.env`; there is no committed default password.
7. **`/metrics` shows no application series.** Check worker count — multiple
   workers split in-process counters — and confirm `METRICS_ENABLED=true`.

## G. KubeNine-specific preparation

KubeNine is Kubernetes-oriented, so expect container and cluster questions.

- Be ready to whiteboard: pod → Deployment → ReplicaSet → Service → Ingress.
- Explain why readiness and liveness differ, with an example of each failing.
- Explain why a SQLite app cannot scale horizontally and what you would change.
- Know what ConfigMap and Secret do, and why base64 is **not** encryption.
- Know what a PVC needs: a StorageClass, an access mode and a claim.
- Practise until automatic: `kubectl get pods -n cloudtaskops`,
  `kubectl describe pod <name>`, `kubectl logs <name> --tail=100`,
  `kubectl exec -it <name> -- sh`,
  `kubectl port-forward -n cloudtaskops svc/cloudtaskops 8080:80`,
  `kubectl apply -k k8s/`.
- Explain your security context: non-root uid 1000, read-only root filesystem,
  dropped capabilities, resource requests/limits, and the writable `/tmp`
  `emptyDir`.
- Say honestly: "I used minikube locally and deployed there for real; I have
  not created a managed cloud cluster."

## H. Questions about AI-generated code — honest guidance

Be direct. Do not deny using tools; show that you understand and verified the
result. Use these sentences almost exactly:

- **"I directed, reviewed, tested and understood every line. AI assisted with
  drafting, and I verified by running commands."** Add: "It is a self-directed
  portfolio project, not production ownership."
- **"How do you know you understand it?"** "I can explain any file and point to
  changes I made when tests or scans failed — for example the Trivy stale-SBOM
  fix and the one-worker metrics fix."
- **"What did you fix yourself?"** Give one concrete example from section 95,
  then say how you verified it with a command.
- **"What would you change if you rewrote it?"** Answer 97.
- **"How do you avoid blindly trusting generated code?"** Answer 96.
- **Never say:** "I wrote everything myself", "the AI guaranteed it works", or
  "this was a production system I owned." None of those are true.

## I. Final checklist before the interview

- [ ] Can you explain every answer without reading it?
- [ ] Can you state 91 tests and 94.6% branch coverage from memory?
- [ ] Can you say clearly that this is a self-directed learning project?
- [ ] Can you run the app and the five-minute demo from memory?
- [ ] Can you name the three CI jobs and the two green run ID sets?
- [ ] Do you know that only `linux/arm64` was built and tested?
- [ ] Can you explain the Trivy false positive and the gitleaks allowlist?
- [ ] Can you explain ProxyFix, CSRF, the API key and demo-mode enforcement?
- [ ] Can you describe the real minikube deployment and pod recovery?
- [ ] Can you describe Render deployment and the manual rollback procedure?
- [ ] Are you ready to say "I have not done that yet" honestly?

## J. Real incidents from this project — how to explain them

### The GitHub Actions Trivy failure

> "My first CI run (`48743462559`) passed lint, tests on 3.12 and 3.13, the
> Docker build and the smoke test, but the Trivy scan failed. I opened the
> failed log with `gh run view --log-failed` and found HIGH findings in Debian
> base packages — glibc, OpenSSL and zstd — plus one for `setuptools`. I
> patched the base image with `apt-get upgrade` in the runtime stage and
> uninstalled the unused base-image `setuptools`. The last finding was a false
> positive from a stale `bom.cdx.json` shipped by pip; the JSON report showed
> `AnalyzedBy: sbom`. I removed that metadata, rebuilt, ran Trivy locally until
> it exited 0 with 0 HIGH/CRITICAL, pushed, and watched runs `48745450122`,
> `48745924036` and `48755275521` pass. I also pinned actions to full SHAs and
> added gitleaks, SBOM and report artifacts."

Lesson: **read the failing step's log before changing code, and verify a fix
locally before pushing.**

### The gitleaks false positives

> "The new secret-scanning job flagged documentation curl examples. I did not
> disable the scanner. I added a narrow allowlist in `.gitleaks.toml` for the
> exact placeholder patterns, kept the default rules and full-history scan,
> and confirmed 0 leaks. No real credential is ignored."

### The public demo write problem

> "I tested the live API after deployment and found that POST and DELETE could
> still reach handlers, which is unsafe for a public sample-data site. I added
> a read-only guard in `before_request` that rejects POST/PUT/PATCH/DELETE with
> 403 when `DEMO_MODE=true`, before API-key and CSRF checks. I hid mutation
> controls in the UI and added tests proving every mutation route returns 403,
> even with an API key. Local development keeps full CRUD."

### The real Kubernetes deployment

> "The old report only rendered manifests with `kubectl kustomize`. I started
> minikube with the Docker driver, loaded the local image, applied `k8s/`, and
> watched the rollout succeed. The pod was 1/1 Running with 0 restarts, the PVC
> was Bound, port-forwarded requests returned 200, a demo-mode POST returned
> 403, and the pod ran as uid 1000. I deleted the pod deliberately and watched
> it recover while the PVC stayed Bound."

### The Render deployment

> "I created a free Docker web service from `render.yaml` with `/health` as the
> health check and automatic deploys off. Live curl checks confirmed the
> dashboard and `/health`, `/ready`, `/api/tasks`, `/api/stats` and `/metrics`
> responses, plus CSP, HSTS and `nosniff` headers. I documented spin-down,
> ephemeral storage and SQLite data loss, and the manual rollback procedure."

### Questions they may ask about these stories

- **"How did you know it was a false positive?"** "I checked installed packages
  inside the image and `setuptools` was not there; the JSON showed
  `AnalyzedBy: sbom` and debug logs pointed at pip's `bom.cdx.json`."
- **"Why not just add an ignore rule?"** "That hides the finding instead of
  fixing the cause. I removed the stale metadata and kept `exit-code: 1`."
- **"Did you deploy automatically?"** "No. Auto-deploy is off; CI only validates."
- **"Why not add login to the demo?"** "Authentication was out of scope; a
  server-side read-only flag is an honest control for sample data."

---

## K. Practical exercises — do these yourself

Each exercise must be done by you, not just read. Write down the command and
what you actually saw. These observations become interview evidence.

### K1. Run the app

- **Task:** Start the local development server and prove it is on loopback.
- **Commands:**

  ```bash
  git clone https://github.com/mandalbikash52012-oss/CloudTaskOps.git
  cd CloudTaskOps
  python3 -m venv .venv && source .venv/bin/activate
  python -m pip install -r requirements.txt -r requirements-dev.txt
  python run.py
  # in a second terminal:
  curl -s http://127.0.0.1:5000/health
  curl -s http://127.0.0.1:5000/api/stats
  ```

- **Expected observation:** The server listens on `127.0.0.1:5000`, not all
  interfaces. `/health` returns JSON with `database: ok`; `/api/stats` returns
  JSON with `total: 6`.
- **Be ready to say:** why `run.py` defaults to loopback and production uses
  Gunicorn via `wsgi.py`.

### K2. Build the Docker image

- **Task:** Build and run the image locally.
- **Commands:**

  ```bash
  docker build -t cloudtaskops:local .
  docker run -d --name cloudtaskops-local -p 127.0.0.1:8000:8000 cloudtaskops:local
  curl -s http://127.0.0.1:8000/health
  docker exec cloudtaskops-local whoami
  docker exec cloudtaskops-local python -c 'import os; print(os.getuid())'
  docker inspect --format '{{.State.Health.Status}}' cloudtaskops-local
  docker rm -f cloudtaskops-local
  ```

- **Expected observation:** Build succeeds on `linux/arm64`; `/health` is 200;
  `whoami` is `appuser`; uid is non-zero; health status becomes `healthy`.
- **Be ready to say:** that `linux/amd64` was **not** built or tested here.

### K3. Explain the Dockerfile

- **Task:** Read [`Dockerfile`](Dockerfile) and annotate each stage in your own
  words.
- **Commands:**

  ```bash
  sed -n '1,80p' Dockerfile
  docker image inspect cloudtaskops:local --format '{{.Config.User}} {{.Config.ExposedPorts}}'
  ```

- **Expected observation:** Two stages; `USER appuser`; port 8000; a
  `HEALTHCHECK` using `urllib`; one Gunicorn worker with four threads; the
  `bom.cdx.json` and `setuptools` removals with comments explaining why.
- **Be ready to say:** which lines address the Trivy findings and why health
  checks use Python instead of curl.

### K4. Run automated tests

- **Task:** Reproduce the test and coverage numbers yourself.
- **Commands:**

  ```bash
  python -m pytest -q --cov=app --cov-report=term-missing
  ruff format --check app tests run.py wsgi.py
  ruff check app tests run.py wsgi.py
  python -m pip_audit -r requirements.txt
  ```

- **Expected observation:** `91 passed`; coverage `94.6%`; Ruff reports clean;
  pip-audit reports no known vulnerabilities. Versions in this session: Python
  3.15.2, macOS arm64.
- **Be ready to say:** how tests isolate the database and what the coverage
  does **not** prove.

### K5. Inspect CI logs

- **Task:** Read a real GitHub Actions run, including a failed one.
- **Commands:**

  ```bash
  gh run list --repo mandalbikash52012-oss/CloudTaskOps --limit 10
  gh run view 48743462559 --log-failed
  gh run view 48745450122
  ```

- **Expected observation:** The first run failed at Trivy; the later run shows
  all three jobs green. Job names are lint/test, secrets, and container.
- **Be ready to say:** the exact finding that caused the failure and how it was
  fixed. If you cannot access GitHub locally, read the report instead.

### K6. Troubleshoot a failed container

- **Task:** Deliberately break a container and diagnose it from logs.
- **Commands:**

  ```bash
  docker run -d --name cloudtaskops-bad -e PORT=abc -p 127.0.0.1:8001:8000 cloudtaskops:local
  docker ps -a --filter name=cloudtaskops-bad
  docker logs cloudtaskops-bad
  docker rm -f cloudtaskops-bad
  # now rerun correctly and confirm recovery
  docker run -d --name cloudtaskops-good -p 127.0.0.1:8000:8000 cloudtaskops:local
  curl -s http://127.0.0.1:8000/health
  docker rm -f cloudtaskops-good
  ```

- **Expected observation:** The bad container exits; logs show Gunicorn
  rejecting the invalid `PORT` value. The corrected container returns 200.
- **Be ready to say:** your order of checks — logs first, then env vars, then
  port mapping — and that you change one thing at a time.

### K7. Deploy locally to Kubernetes

- **Task:** Deploy the real manifests and observe recovery.
- **Commands:**

  ```bash
  minikube start --driver=docker
  docker build -t cloudtaskops:local .
  minikube image load cloudtaskops:local
  kubectl apply -k k8s/
  kubectl get all -n cloudtaskops
  kubectl rollout status deployment/cloudtaskops -n cloudtaskops
  kubectl get pvc -n cloudtaskops
  kubectl exec -it deployment/cloudtaskops -n cloudtaskops -- id
  kubectl port-forward -n cloudtaskops svc/cloudtaskops 8080:80
  # in another terminal:
  curl -s http://127.0.0.1:8080/health
  curl -s http://127.0.0.1:8080/ready
  curl -s -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:8080/api/tasks \
    -H 'Content-Type: application/json' -d '{"title":"x"}'
  kubectl delete pod -l app=cloudtaskops -n cloudtaskops
  kubectl get pods -n cloudtaskops
  kubectl get pvc -n cloudtaskops
  ```

- **Expected observation:** Namespace, ConfigMap, PVC, Deployment and Service
  created; rollout succeeds; pod 1/1 Running with 0 restarts; uid 1000; PVC
  `Bound`; reads 200 and the demo-mode POST 403; after deletion a new pod is
  created and the PVC stays `Bound`.
- **Be ready to say:** why there is one replica, what each probe does, and why
  ClusterIP needs port-forward.

### K8. Explain Terraform configuration

- **Task:** Validate the Terraform and explain each variable and resource.
- **Commands:**

  ```bash
  cd terraform
  terraform fmt -check -recursive
  terraform init -backend=false
  terraform validate
  cd ..
  ```

- **Expected observation:** Both checks pass. `variables.tf` has validation
  blocks; CIDRs reject `0.0.0.0/0` and the port is limited to 1–65535.
- **Be ready to say:** that nothing was applied and no AWS resources exist.
  Never run `apply` during an interview exercise.

### K9. Interpret Grafana metrics

- **Task:** Start the monitoring stack and read the panels.
- **Commands:**

  ```bash
  cp monitoring/.env.example monitoring/.env
  # edit monitoring/.env and set GRAFANA_ADMIN_PASSWORD to a generated value:
  python3 -c "import secrets; print(secrets.token_urlsafe(24))"
  docker compose up -d --build
  docker compose -f monitoring/docker-compose.monitoring.yml up -d
  curl -s http://127.0.0.1:9090/api/v1/targets
  curl -s http://127.0.0.1:3000/api/health
  docker compose -f monitoring/docker-compose.monitoring.yml down -v
  docker compose down
  ```

- **Expected observation:** Prometheus and Grafana listen on loopback only;
  Grafana rejects `admin/admin`; both targets are `up`; the dashboard is
  provisioned. After traffic,
  `sum(cloudtaskops_http_requests_total)` returns a number > 0.
- **Be ready to say:** what `rate()` and `histogram_quantile(0.95, ...)`
  compute, why panels are empty at first, and why the error-rate expression
  uses a `0.001` floor.

### K10. Explain security restrictions

- **Task:** Prove that the demo is read-only and headers are present.
- **Commands:**

  ```bash
  curl -s -D - http://127.0.0.1:8000/ -o /dev/null
  curl -s -D - -X POST http://127.0.0.1:8000/api/tasks \
    -H 'Content-Type: application/json' -d '{"title":"x"}' -o /dev/null
  curl -s -D - -X POST http://127.0.0.1:8000/api/tasks \
    -H 'Content-Type: application/json' -H 'X-API-Key: wrong' \
    -d '{"title":"x"}' -o /dev/null
  ```

  The first two commands behave differently depending on `DEMO_MODE`. To see
  the public behaviour, repeat them against
  <https://cloudtaskops.onrender.com>.
- **Expected observation:** Locally with `DEMO_MODE=false`, a valid JSON POST
  creates a task (201) and a wrong API key gives 403 when one is configured.
  On the live demo, every mutation returns 403 with `error.code = "forbidden"`.
  Headers include CSP, `nosniff`, `DENY`, `Referrer-Policy`; HSTS appears on
  HTTPS.
- **Be ready to say:** the order of checks — demo mode, then API key, then
  CSRF for web forms — and what a same-origin redirect protects against.

### K11. Describe cloud deployment and rollback

- **Task:** Explain the deployment without changing anything live.
- **Commands:**

  ```bash
  curl -s -D - https://cloudtaskops.onrender.com/health
  curl -s https://cloudtaskops.onrender.com/ready
  curl -s https://cloudtaskops.onrender.com/api/tasks | python3 -m json.tool
  curl -s -o /dev/null -w '%{http_code}\n' -X POST \
    https://cloudtaskops.onrender.com/api/tasks \
    -H 'Content-Type: application/json' -d '{"title":"x"}'
  grep -n 'autoDeployTrigger\|generateValue\|DEMO_MODE' render.yaml
  ```

- **Expected observation:** Reads return 200, the mutation returns 403, and
  `render.yaml` shows manual deploys, a generated secret and demo mode on.
- **Be ready to say:** the rollback steps in answer 90, and that free-tier data
  is ephemeral so a redeploy regenerates sample data. Say clearly that you have
  not performed a real rollback.

---

## L. One-page cheat sheet

- Flow: browser → Gunicorn (1 worker, 4 threads) → Flask factory → middleware →
  web/API/system routes → TaskService → TaskRepository → SQLite.
- Tests: 91 original + 58 platform tests, 6 Playwright E2E. CI: five jobs,
  lint matrix, secrets, Postgres platform job, container build/scan. Latest
  verified run is linked from the final verification report.
- Security: ProxyFix + Secure/`HttpOnly`/`SameSite=Lax` cookies, CSRF on forms,
  JSON-only API + optional key with `compare_digest`, demo-mode 403, strict
  CSP, same-origin redirects, non-root container.
- Observability: four bounded-label metrics, `/health`, `/ready`, `/metrics`,
  four alert rules, loopback-only Prometheus/Grafana with a generated password.
- Deployments: minikube v1.39.0 / Kubernetes v1.37.0 real rollout and recovery;
  Render free read-only demo, manual deploy and manual rollback. Staging plan
  for v2.0.0 is prepared but not deployed ($51/month recommended).
- V2 platform: Flask-Login + SQLAlchemy/PostgreSQL, RBAC/workspace isolation,
  incidents and MTTR, SSRF-safe monitor with DNS pinning, DB job queue,
  Prometheus/Grafana/Loki, Mailpit email, OpenAPI/Swagger UI, 20 screenshots.
- Honesty: self-directed portfolio project; AI assisted with drafting; only
  `linux/arm64` was built; Terraform was validated, never applied; no paid
  resources, no merge to main, no public v2 deployment.

---

## M. Five-minute v2 demonstration

Use `docs/DEMO_GUIDE.md`. In short: start with `sh scripts/start-demo.sh`, sign
in with the local-only credentials, switch to the labelled showcase workspace,
show real metric cards and date filter, create/assign/move a task, show an
incident timeline, run a service check, show a webhook deployment record, export
the CSV, toggle dark mode and show mobile navigation.

## N. Explaining AI-assisted work honestly

Say: "This is a personal engineering project, not employment. I used AI as a
learning assistant to draft and explain code, but I ran every command, wrote
and fixed the tests, rebuilt containers after real failures and recorded only
observed results. For example, I found and fixed a worker healthcheck that
inherited an HTTP probe, a CSP issue that blocked inline chart styles, and a
Prometheus label bug that made app latency appear as zero."

Do not claim employment, customers, certifications or production traffic. Be
ready to open `FINAL_VERIFICATION_REPORT.md` and show the exact commands and
results.
