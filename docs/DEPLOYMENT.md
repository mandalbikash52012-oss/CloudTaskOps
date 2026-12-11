# Deployment guide

CloudTaskOps can run in four ways: locally with Python, locally with Docker
Compose, on a free Render web service, or as optional Kubernetes and Terraform
demonstrations. This guide explains how to start each one and what to expect.

> **Scope and honesty:** no paid resources were created and no payment information
> was entered during this project. CI **does not deploy** anything — it only
> checks, builds an image locally and scans it. All deployment is manual. The
> public Render service is a read-only demonstration, not a production service.

Get a portable copy of the code first:

```bash
git clone https://github.com/mandalbikash52012-oss/CloudTaskOps.git cloudtaskops
cd cloudtaskops
```

Related reading: [architecture](ARCHITECTURE.md), [API guide](API.md),
[monitoring](MONITORING.md), [troubleshooting](TROUBLESHOOTING.md) and the
[runbook](RUNBOOK.md).

## Cloud deployment flow

Render deploys manually; CI only validates the same source. The diagram shows
the boundary between automated checks and a human decision.

```mermaid
flowchart TB
    Dev[Developer commits on a branch] --> PR[Pull request to main]
    PR --> CI[GitHub Actions: lint, tests, scans, build, smoke test]
    CI --> Review[Human reviews checks and diff]
    Review -->|Approved| Merge[Merge into main]
    Merge --> Manual[Human triggers Render deploy from dashboard]
    Manual --> Build[Render builds Docker image from render.yaml]
    Build --> Secret[Render generates SECRET_KEY; DEMO_MODE=true]
    Secret --> Live[Free Docker web service at cloudtaskops.onrender.com]
    Live --> Verify[Verify /health, /ready and read-only 403]
    Verify --> Rollback[Manual rollback: redeploy previous commit/image]
    CI -.->|No automatic deploy| Manual
```

---

## 1. Run locally with Python

This is the fastest way to develop and the only mode with full create/edit/delete
behaviour by default.

```bash
python3 --version                  # 3.12 or newer
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env               # only if .env does not exist yet
python run.py
curl -i http://127.0.0.1:5000/health
```

Open <http://127.0.0.1:5000>. `run.py` binds to **127.0.0.1** on port 5000 by
default. It uses Flask's built-in server, which is fine for development but not
for sharing. The app writes its SQLite file to `instance/cloudtaskops.db`.

To change the port or bind address: `PORT=5001 python run.py` or
`HOST=0.0.0.0 python run.py` (only when you intend network access and have added
your own access controls).

**Why this works:** the virtual environment isolates dependencies, and `.env`
supplies configuration without putting secrets in source code. The template
[`.env.example`](../.env.example) documents every setting.

---

## 2. Run locally with Docker Compose

The compose file builds the same multi-stage image used in CI and on Render. It
keeps the app on **127.0.0.1:8000** so the demo cannot be reached from the local
network.

```bash
docker --version
cp .env.example .env                          # if .env is missing
docker compose config -q                      # validate the file
docker compose up -d --build
docker compose ps
docker compose logs -f app
curl -i http://127.0.0.1:8000/health
curl -i http://127.0.0.1:8000/ready
```

The database lives in the named volume `task-data`, mounted at `/app/instance`,
so it survives container restarts on your machine. The container runs Gunicorn
as the non-root user `appuser` with **one worker and four threads**; one worker
keeps in-process Prometheus metrics consistent. The image is tagged
`cloudtaskops:local`.

Useful commands:

```bash
docker compose down                           # stop, keep the volume
docker compose down -v                        # stop and delete the volume/data
docker exec cloudtaskops-app whoami           # prints appuser
docker volume ls                              # look for task-data
```

**Why this works:** the `ports` entry maps loopback port 8000 to the container,
while Gunicorn inside the container listens on `0.0.0.0:${PORT}`. That lets the
same image work locally and on Render, where the platform injects its own `PORT`.

---

## 3. Deploy on Render (free Docker web service)

Documentation was checked against official Render pages on 2026-12-11:

- <https://render.com/docs/free>
- <https://render.com/docs/docker>
- <https://render.com/docs/blueprint-spec>
- <https://render.com/docs/web-services>

Re-check those pages before deploying: free-tier terms can change.

### 3.1 What gets deployed

[`render.yaml`](../render.yaml) describes one **free** Docker web service named
`cloudtaskops` in the Oregon region. Key points:

- `runtime: docker` and `plan: free`; the health check path is `/health`.
- `autoDeployTrigger: "off"` — pushing to Git does **not** trigger a deploy. You
  deploy manually from the dashboard.
- `SECRET_KEY` uses `generateValue: true`, so Render creates a strong random
  signing key. Do not put a real secret in the file.
- `DEMO_MODE` is `true`: all POST/PUT/PATCH/DELETE requests get HTTP 403, and
  mutation controls are hidden in the UI. This is the compensating control for
  having no user authentication — it is **not authentication**.
- `API_KEY` uses `sync: false`, so Render prompts for a value. Leave it empty if
  you do not want API-key access control.
- No database is declared on purpose. SQLite on a free instance is ephemeral;
  moving to PostgreSQL is a future improvement.

The image runs Gunicorn with **one worker and four threads** and binds `${PORT}`,
which Render sets (the container default is 8000).

### 3.2 Create the service

1. Sign up at <https://dashboard.render.com/register> using GitHub and authorise
   access to your repository. Push the project to GitHub first — a local folder
   alone cannot be deployed.
2. In the dashboard choose **New → Blueprint**, select the repository containing
   `render.yaml`, and confirm the single `cloudtaskops` service.
3. Enter or leave blank the prompted `API_KEY` value. Never reuse a real
   password.
4. Choose **Apply**. Creating the service and building it are deliberate manual
   actions you authorise; CI never does this.

Alternative: choose **New → Web Service** and set the runtime to **Docker**, the
Dockerfile path to `./Dockerfile`, the branch to `main`, the plan to **Free**, and
the health check path to `/health`. Add the environment values listed in
`render.yaml`: a generated `SECRET_KEY`, `DATABASE_PATH=instance/cloudtaskops.db`,
`LOG_LEVEL=INFO`, `DEMO_MODE=true`, `SEED_DEMO_DATA=true`, `CSRF_ENABLED=true`,
`METRICS_ENABLED=true`, `SECURE_HEADERS_ENABLED=true`, `FLASK_DEBUG=false`, and
an optional `API_KEY`.

### 3.3 Verify the deployment

After the deploy status is **Live**, use your own `onrender.com` URL:

```bash
curl -i https://cloudtaskops.onrender.com/health
curl -i https://cloudtaskops.onrender.com/ready
curl -i https://cloudtaskops.onrender.com/api/tasks
curl -i https://cloudtaskops.onrender.com/api/stats
curl -i https://cloudtaskops.onrender.com/metrics
```

Expected: HTTP 200 on the read endpoints, with secure headers including CSP,
HSTS, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` and
`Referrer-Policy`. If `API_KEY` is set, add `-H "X-API-Key: YOUR_KEY"`. A write
probe such as `POST /api/tasks` should return HTTP 403 with
`error.code = "forbidden"`.

A free service was created from this blueprint and checked with real requests on
2026-12-11: `/health`, `/ready` and `/api/tasks` returned 200, `POST /api/tasks`
returned 403, and the response header `x-render-origin-server: gunicorn` was
present. That was a point-in-time check, not an uptime claim.

### 3.4 Free-tier limitations to expect

- The service **spins down after about 15 minutes without traffic**. The next
  request wakes it, usually within about a minute.
- Free instance hours and build minutes are limited per workspace.
- The filesystem is **ephemeral**: SQLite data is lost on redeploy, restart or
  spin-down, and a fresh database with sample tasks is created on the next boot.
- One instance only; no persistent disk and no shell access.
- Reserved ports `18012`, `18013` and `19099` cannot be used.

These limits are acceptable for a read-only demo. They are why this is not a
durable production deployment. Common fixes are in [troubleshooting](TROUBLESHOOTING.md#8-render).

---

## 4. Kubernetes and Terraform (demonstrations only)

### Kubernetes

[`k8s/`](../k8s/) contains manifests for an optional local Minikube demo:
namespace, ConfigMap, example Secret, PVC, Deployment, Service and
Kustomization. They are validated with `kubectl kustomize`, but **no cluster was
created** by this project and no managed cluster is paid for.

```bash
docker build -t cloudtaskops:local .
minikube image load cloudtaskops:local
cp k8s/secret.yaml.example k8s/secret.yaml   # edit locally; never commit it
kubectl apply -f k8s/secret.yaml
kubectl apply -k k8s/
kubectl get all -n cloudtaskops
kubectl port-forward -n cloudtaskops svc/cloudtaskops 8080:80
curl -i http://127.0.0.1:8080/health
```

The Deployment uses one replica with the `Recreate` strategy because SQLite is a
single file on a `ReadWriteOnce` volume. Full details are in
[Kubernetes notes](KUBERNETES.md).

### Terraform

[`terraform/`](../terraform/) describes an example AWS VPC, subnet, security
group and EC2 instance. Only local `fmt`, `init -backend=false` and `validate`
were run. **`plan` with credentials, `apply` and `destroy` were not run, and no
AWS resource was provisioned.**

```bash
cd terraform
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

Do not run `terraform apply` unless you explicitly intend to create billable
resources, and destroy them afterwards. See [Terraform notes](TERRAFORM.md).

---

## 5. Rollback

There is **no automated rollback**. Auto-deploy is off, and CI never deploys, so
rollback is a manual Render action.

1. Open the service in the Render Dashboard and select **Deploys**.
2. Find the latest deploy with status **Live** that you know was good.
3. Open it and choose **Redeploy**. Render rebuilds that commit/image. This is
   the rollback: a manual redeploy of a previous successful image or commit.
4. Wait for **Live** again, then re-check `/health`, `/ready` and `/api/tasks` as
   shown in section 3.3.
5. If the bad change is in Git, revert it (`git revert <bad-commit>` and
   `git push origin main`) to prevent a future manual deploy from repeating it.
   Pushing alone does not deploy anything because `autoDeployTrigger` is off.
6. Data created by the bad deploy is not restored: the free tier uses an
   ephemeral filesystem and SQLite.

See [runbook section 8](RUNBOOK.md#8-rollback) for the same procedure with
explanations.

---

## 6. What is deliberately not done

- No payment information was entered and no paid resources were created.
- No PostgreSQL database, persistent disk, autoscaling or managed Kubernetes
  cluster was provisioned.
- No user authentication, rate limiting or audit trail exists. The public
  service is read-only instead.
- CI does not publish an image and does not deploy to any environment.

For the security controls and what the verification actually proves, see
[security implementation and verification](SECURITY.md) and the
[root security policy](../SECURITY.md).
