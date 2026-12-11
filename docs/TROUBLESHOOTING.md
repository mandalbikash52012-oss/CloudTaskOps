# Troubleshooting guide

Work from the outside in: **port → process → logs → dependency → configuration**.
Copy exact error messages into your notes; do not guess. For ordered recovery
procedures, see the [runbook](RUNBOOK.md).

## Get the code first

These commands work on any machine. There are no machine-specific paths in this
project.

```bash
git clone https://github.com/mandalbikash52012-oss/CloudTaskOps.git cloudtaskops
cd cloudtaskops
```

All commands below assume you are in that project root (the folder containing
`run.py`, `Dockerfile` and `docs/`).

## Quick diagnostic table

| Symptom | First command | Likely cause |
|---------|---------------|--------------|
| `ModuleNotFoundError: Flask` | `which python3; .venv/bin/python -m pip list \| grep Flask` | Wrong Python/venv. |
| Port already in use | `lsof -i :5000` | Another process holds the port. |
| `permission denied` on database | `ls -l instance/` | Wrong file owner or read-only filesystem. |
| 403 on form submit | Check page for a CSRF token | Missing/refreshed session or token, or read-only demo mode. |
| 403 on API call | `curl -i .../api/tasks` | `API_KEY` is set and header missing, or `DEMO_MODE=true`. |
| 400 with `error.details` | Read the JSON body | Validation failed; fix the named field. |
| 413 | Check request size | Body exceeds the 1 MiB limit. |
| 503 from `/health` | Check DB path and logs | Database file unreachable. |
| Container unhealthy | `docker inspect --format '{{json .State.Health}}' cloudtaskops-app` | Probe cannot reach the app. |
| Pod `CrashLoopBackOff` | `kubectl describe pod ...` then `kubectl logs ...` | Bad image, missing config or probe failure. |
| Prometheus target `DOWN` | `curl :9090/api/v1/targets` | Wrong target/address or app not running. |
| Empty Grafana panels | Check time range and wait 2–3 minutes | `rate()` needs multiple samples. |

## 1. Local Python

```bash
python3 --version                  # should be 3.12 or newer
python3 -m venv .venv              # recreate if the venv is broken
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env               # only if .env does not exist yet
python run.py                      # http://127.0.0.1:5000
curl -i http://127.0.0.1:5000/health
```

- `Address already in use`: find and stop the old process
  (`lsof -i :5000`), or run `PORT=5001 python run.py`.
- `No module named app`: you are not in the project root, or the venv is not
  activated.
- Database errors after moving the folder: set an absolute `DATABASE_PATH`, or
  recreate `instance/` with `mkdir -p instance`.
- The dev server binds to **127.0.0.1** by default. Use `HOST=0.0.0.0` only when
  you intentionally need access from another device, and add your own access
  controls first.

## 2. Tests and lint

```bash
ruff format --check app tests run.py wsgi.py
ruff check app tests run.py wsgi.py
python -m pytest -v --cov=app --cov-report=term-missing --cov-fail-under=90
```

- `ruff` reports `E501`: shorten the line (project limit is 100 characters).
- A test fails after you edit code: read the assertion first, then the
  traceback. Tests use temporary databases, so failures are reproducible.
- Coverage below **90%**: add tests for the missing lines shown by
  `--cov-report`. CI uses the same gate.

## 3. Docker

```bash
docker --version
docker info                                   # daemon must be running
docker compose config -q                      # validate compose syntax
cp .env.example .env                          # if .env is missing
docker compose up -d --build
docker compose logs -f app
docker compose ps
curl -i http://127.0.0.1:8000/health
```

- `Cannot connect to the Docker daemon`: start Docker Desktop.
- Build fails on `pip install`: check internet access and pinned versions in
  [`requirements.txt`](../requirements.txt).
- `docker compose up` fails with an env warning: copy `.env.example` to `.env`.
- Container starts then exits: `docker compose logs app` (or
  `docker logs cloudtaskops-app`).
- Container unhealthy: `docker inspect --format '{{json .State.Health}}' cloudtaskops-app`.
- Non-root check: `docker exec cloudtaskops-app whoami` should print `appuser`.
- Data disappears: check that the `task-data` volume is still mounted
  (`docker volume ls`).
- The app port is bound to **127.0.0.1:8000** only. This is deliberate: the demo
  must not be published on the local network. Container-side Gunicorn still
  binds `0.0.0.0` so the same image works on Render.

## 4. GitHub Actions

- Workflow shows a YAML parse error: run any YAML parser locally on
  [`.github/workflows/ci.yml`](../.github/workflows/ci.yml). Check indentation;
  never use tabs.
- `ruff format --check` fails in CI but passes locally: check line endings and
  that you committed every file.
- Coverage gate fails: run the exact pytest command from the workflow locally
  (see section 2); the gate is now 90%.
- Trivy finds a HIGH/CRITICAL issue: upgrade the affected pin in
  [`requirements.txt`](../requirements.txt) or the base image in the
  [`Dockerfile`](../Dockerfile), then rebuild and retest. See the
  [runbook](RUNBOOK.md#4-trivy-vulnerability-findings).
- Gitleaks finds a secret: rotate it if real. Only the exact documented
  placeholder curl commands are allowlisted in
  [`.gitleaks.toml`](../.gitleaks.toml), with default rules still enabled.
- CI has three jobs (`lint-and-test`, `secrets`, `container`). It **never** builds
  for publishing, pushes an image or deploys. A green run only means the checks
  passed.

## 5. Kubernetes (Minikube)

```bash
minikube status
docker build -t cloudtaskops:local .
minikube image load cloudtaskops:local
# alternative: eval $(minikube docker-env) && docker build -t cloudtaskops:local .
kubectl apply -k k8s/
kubectl get all -n cloudtaskops
kubectl describe pod -n cloudtaskops -l app=cloudtaskops
kubectl logs -n cloudtaskops -l app=cloudtaskops --tail=100
kubectl port-forward -n cloudtaskops svc/cloudtaskops 8080:80
curl -i http://127.0.0.1:8080/health
```

- `ImagePullBackOff`: the image does not exist inside Minikube. Load it.
- `Pending` pod: describe it; usually insufficient resources or no PV.
- Readiness failing: check the probe path and the container `PORT`.
- `Forbidden` from `runAsNonRoot`: the image must declare a numeric non-root
  user (`appuser`, UID 1000).
- Clean up: `kubectl delete -k k8s/` then `minikube stop` if desired.
- The manifests are a demonstration; no managed cluster was created by this
  project. See [Kubernetes notes](KUBERNETES.md).

## 6. Terraform (demonstration only)

```bash
cd terraform
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
cp terraform.tfvars.example terraform.tfvars
terraform plan -var-file=terraform.tfvars
```

- `validate` fails: fix the HCL syntax before doing anything else.
- `plan` asks for `key_pair_name`: create or choose a key pair in AWS first.
- Credential errors: configure AWS CLI profiles; never hardcode keys.
- **Do not run `terraform apply` unless you explicitly intend to create and pay
  for resources.** Remove demonstration resources with
  `terraform destroy -var-file=terraform.tfvars` when finished.
- No AWS resources were created during verification. See
  [Terraform notes](TERRAFORM.md).

## 7. Monitoring

Start the app first, then the optional monitoring stack. Both admin interfaces
are bound to loopback only (**127.0.0.1**), so they are not exposed on the local
network.

```bash
docker compose up -d --build
cp monitoring/.env.example monitoring/.env
# Generate a password and put it in monitoring/.env:
python3 -c "import secrets; print(secrets.token_urlsafe(24))"
docker compose -f monitoring/docker-compose.monitoring.yml up -d
```

A Grafana password is **required**: there is no committed `admin/admin` default.
Compose uses `GF_SECURITY_ADMIN_PASSWORD` from `monitoring/.env` and refuses to
start if it is missing. `monitoring/.env` is git-ignored.

```bash
docker compose -f monitoring/docker-compose.monitoring.yml logs -f prometheus
curl -s http://127.0.0.1:9090/-/ready
curl -s http://127.0.0.1:9090/api/v1/targets
curl -s http://127.0.0.1:9090/api/v1/alerts
curl -s -u "$GRAFANA_ADMIN_USER:$GRAFANA_ADMIN_PASSWORD" http://127.0.0.1:3000/api/health
```

- `GRAFANA_ADMIN_PASSWORD` empty or error about a required variable: generate a
  value into `monitoring/.env` and restart the stack.
- Target `DOWN`: the app is not on port 8000, or `extra_hosts` is missing on
  Linux. Check `host.docker.internal:8000` from inside the Prometheus container.
- Empty panels: `rate()` needs at least two samples; wait 2–3 minutes and set
  the dashboard time range to `now-15m`.
- Dashboard not imported: check the provisioning mount paths and Grafana logs.
- Metrics missing after a restart: Gunicorn workers hold metrics in memory.
  This image uses one worker with threads; multiple workers require
  `PROMETHEUS_MULTIPROC_DIR`. See [monitoring](MONITORING.md).

## 8. Render

See [deployment](DEPLOYMENT.md), especially its failure table. Most failures are:
wrong runtime setting (use **Docker**), wrong port binding, missing generated
`SECRET_KEY`, an API key you forgot to send, or read-only mode (`DEMO_MODE=true`)
blocking writes with 403.

Free-tier services spin down when idle; the first request wakes them. SQLite data
is ephemeral and does not survive a restart or redeploy.

## 9. Reading structured logs

Every request emits one JSON line:

```json
{"timestamp":"...","level":"INFO","logger":"app","message":"http_request",
 "method":"POST","path":"/api/tasks","endpoint":"api.create_task",
 "status":201,"duration_ms":12.4}
```

Useful fields: `message`, `status`, `endpoint`, `duration_ms`, and `error_type`
on unhandled exceptions. Errors include an `exception` field with the traceback
that is **never** returned to the client.

## 10. Last resort checklist

1. Reproduce the problem with the smallest possible command.
2. Confirm you are in the project root (run `ls run.py Dockerfile docs`).
3. Confirm the correct Python/venv or Docker context.
4. Read the exact error message and search it in the docs or the official site.
5. Change **one** thing, then re-run the same check.
6. Write down what changed so the fix is repeatable.

For security-related details and what scans do not prove, see
[security implementation and verification](SECURITY.md). For reporting a
vulnerability privately, see the [root security policy](../SECURITY.md).
