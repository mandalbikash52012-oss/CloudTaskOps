# Runbook: step-by-step recovery procedures

This runbook gives short, repeatable procedures for the failures most likely to
happen while working with CloudTaskOps. Work from the outside in:
**port → process → logs → dependency → configuration**. Read the exact error
message before changing anything, and change one thing at a time.

> **Important:** nothing in CI deploys. The workflow only checks, builds locally
> and scans. Every deployment and every rollback is a deliberate manual action.

If you do not have the code yet, get a portable copy first (these commands work
on any machine with Git):

```bash
git clone https://github.com/mandalbikash52012-oss/CloudTaskOps.git cloudtaskops
cd cloudtaskops
```

For longer explanations and more error messages, see
[troubleshooting](TROUBLESHOOTING.md). For deployment steps, see
[deployment](DEPLOYMENT.md).

---

## 1. Application startup failure (local Python)

Use this when `python run.py` exits or the page does not load.

1. Confirm you are in the project root (`ls app wsgi.py run.py` lists files).
2. Check the Python version: `python3 --version` (3.12 or newer).
3. Recreate the environment if imports fail:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt -r requirements-dev.txt
   ```
4. Start the app and probe it:
   ```bash
   python run.py                       # binds 127.0.0.1:5000 by default
   curl -i http://127.0.0.1:5000/health
   ```
5. If the port is busy, find the process with `lsof -i :5000`, stop it, or run
   `PORT=5001 python run.py`.
6. If imports fail with `No module named app`, you are in the wrong directory or
   the virtual environment is not activated.
7. If Flask reports a configuration error, check `.env` against
   [`.env.example`](../.env.example). Copy the example with
   `cp .env.example .env` and do not commit the copy.
8. Confirm the app is healthy before treating the startup as fixed.

**Why this works:** startup failures are almost always the wrong interpreter, a
missing dependency, a busy port, or a bad environment value. Each step removes
one of those possibilities.

---

## 2. Docker container failure

Use this when the image will not build or the container stops or is unhealthy.

1. Check the daemon and the compose file:
   ```bash
   docker info
   docker compose config -q
   ```
2. Build and start with environment values from the template:
   ```bash
   cp .env.example .env                 # only if .env does not exist yet
   docker compose up -d --build
   docker compose ps
   docker compose logs -f app
   ```
3. Probe the app:
   ```bash
   curl -i http://127.0.0.1:8000/health
   docker inspect --format '{{json .State.Health}}' cloudtaskops-app
   docker exec cloudtaskops-app whoami  # must print appuser
   ```
4. If the container starts then exits, read `docker compose logs app` for the
   exact traceback.
5. If the build fails at `pip install`, check network access and the pins in
   [`requirements.txt`](../requirements.txt).
6. If data disappears, confirm the named volume is still mounted:
   `docker volume ls` and look for `task-data`.
7. The app port is bound to **127.0.0.1:8000** only. If a client on another
   machine cannot reach it, that is intentional for a local demo — do not widen
   the bind without a reason and extra access controls.

**Why this works:** `logs` shows the actual crash, `ps` and `inspect` show whether
the health check passed, and the loopback bind keeps the demo off the local
network.

---

## 3. Failed GitHub Actions pipeline

Use this when a pull request or push shows a red CI check.

1. Open the failing run in the **Actions** tab and read the failed job first.
2. Reproduce locally with the exact commands from
   [`.github/workflows/ci.yml`](../.github/workflows/ci.yml):
   ```bash
   ruff format --check app tests run.py wsgi.py
   ruff check app tests run.py wsgi.py
   python -m pytest -v --cov=app --cov-report=term-missing \
     --cov-fail-under=90
   python -m pip_audit -r requirements.txt --format json
   ```
3. `lint-and-test` job: fix formatting/lint or add tests for uncovered lines.
   The coverage gate is 90%. Actors are pinned to SHAs — do not change a pin
   unless you are deliberately updating the action (see the comments in the
   workflow).
4. `secrets` job: a Gitleaks finding means a pattern looks like a credential.
   Check whether it is real. If it is a real secret, rotate it immediately. If
   it is one of the documented placeholder commands, extend the narrow allowlist
   in [`.gitleaks.toml`](../.gitleaks.toml) with `regexTarget = "match"` and do
   not disable default rules.
5. `container` job: the image is only loaded locally in CI (`load: true`) and is
   never pushed. A smoke-test failure means `/health`, `/ready` or `/api/stats`
   did not respond; check the container log shown in the job.
6. Re-run CI after the fix. Do **not** assume a green CI means a deployment
   happened — it never deploys.

**Why this works:** the three jobs isolate code quality, secrets and the built
image. Reproducing locally turns a remote red check into a fix you can test.

---

## 4. Trivy vulnerability findings

Use this when the `container` job fails at Trivy or a local scan reports issues.

1. See the exact finding. In CI, download the `reports-container` artifact and
   open `trivy-results.json`; locally run:
   ```bash
   trivy image --ignore-unfixed --severity CRITICAL,HIGH cloudtaskops:local
   ```
2. The gate fails only on HIGH/CRITICAL findings that have a fix
   (`ignore-unfixed: true`). Lower-severity issues are reported but do not fail
   the job.
3. For a Python package finding, upgrade the pin in
   [`requirements.txt`](../requirements.txt), reinstall and re-run the tests.
4. For an OS package finding, update the base image in the
   [`Dockerfile`](../Dockerfile). The runtime stage already runs `apt-get upgrade`
   and removes unused `setuptools`; keep those lines when editing.
5. Beware stale SBOM metadata: pip can ship a `bom.cdx.json` that lists packages
   which are not installed. The Dockerfile deletes these files; do not remove
   that cleanup, or Trivy will report phantom findings.
6. Rebuild the image and re-scan:
   ```bash
   docker build -t cloudtaskops:local .
   trivy image --ignore-unfixed --severity CRITICAL,HIGH cloudtaskops:local
   ```
7. If the scan is green but Trivy warns that the Debian version is unsupported,
   record that warning. A green scan is not proof that no vulnerability exists —
   see the explanation in [SECURITY.md](SECURITY.md).

**Why this works:** Trivy compares the image contents with an advisory database.
Fixing the package or the base image removes the match; deleting stale metadata
prevents false matches.

---

## 5. Kubernetes pod failure

Use this when a pod is `CrashLoopBackOff`, `Pending` or not ready. These manifests
are an optional local demonstration; no managed cluster is part of this project.

1. Describe the pod and read its events:
   ```bash
   kubectl get pods -n cloudtaskops -w
   kubectl describe pod -n cloudtaskops -l app=cloudtaskops
   kubectl logs -n cloudtaskops -l app=cloudtaskops --tail=100
   ```
2. `ImagePullBackOff`: the image is missing inside the cluster. Make it available:
   ```bash
   docker build -t cloudtaskops:local .
   minikube image load cloudtaskops:local
   ```
   (or build after `eval $(minikube docker-env)`).
3. `Pending`: describe the pod; look for insufficient CPU/memory or an
   unsatisfied PersistentVolumeClaim. Check `kubectl get pvc -n cloudtaskops`.
4. Readiness or liveness failing: check the probe paths (`/health`, `/ready`)
   and that the container listens on the `PORT` value in the ConfigMap.
5. `Forbidden` from `runAsNonRoot`: the image must declare a numeric non-root
   user. This image runs as `appuser` (UID 1000).
6. Check the app from inside the cluster:
   ```bash
   kubectl port-forward -n cloudtaskops svc/cloudtaskops 8080:80
   curl -i http://127.0.0.1:8080/health
   ```
7. Clean up when finished: `kubectl delete -k k8s/` and, if desired,
   `minikube stop`.

**Why this works:** `describe` shows scheduling and probe events, `logs` shows
application errors, and the image must exist in the cluster's own image store.

---

## 6. Database connectivity failure

Symptoms: `/health` returns 503, `/ready` fails, or writes fail with a SQLite
error such as "unable to open database file" or "readonly database".

1. Check the configured path:
   ```bash
   grep -n DATABASE_PATH .env
   ls -ld instance
   ls -l instance/
   ```
2. Locally the default is `instance/cloudtaskops.db`. The directory must exist
   and be writable by the user running the app. Create it if needed:
   `mkdir -p instance`.
3. In Docker, the path is `/app/instance/cloudtaskops.db` on the `task-data`
   volume. Confirm the mount: `docker inspect cloudtaskops-app` and check the
   `Mounts` section; confirm the volume exists with `docker volume ls`.
4. In Kubernetes, the writable directory is the mounted PVC. Confirm with
   `kubectl get pvc -n cloudtaskops` and check that the pod is not running with a
   read-only root filesystem on that path.
5. If a file has the wrong owner, fix the ownership on the host or recreate the
   volume. Do not work around it by disabling the security context.
6. Probe again and read logs:
   ```bash
   curl -i http://127.0.0.1:5000/health     # local
   curl -i http://127.0.0.1:8000/health     # Docker
   ```
7. Remember: on the free Render tier the container filesystem is ephemeral. A
   fresh database after a restart is expected, not a connectivity bug.

**Why this works:** SQLite is a file. "Connectivity" here means the path exists,
the directory is writable, and the volume/PVC is actually mounted.

---

## 7. Render deployment failure

Use this when a manual deploy on Render fails or the service is unhealthy.

1. Open the service in the Render Dashboard and read the **Deploy Log** for build
   errors and the **Logs** tab for runtime errors.
2. Build failure at `pip install`: compare with a local
   `python -m pip install -r requirements.txt`, then check
   [`requirements.txt`](../requirements.txt).
3. "No port detected": the server must bind the port Render injects. The
   [`Dockerfile`](../Dockerfile) runs Gunicorn with `${PORT}`; do not hardcode a
   different port.
4. Health check failing: confirm `healthCheckPath: /health` in
   [`render.yaml`](../render.yaml) and look for database errors in the logs.
5. 403 on API reads: `API_KEY` is set and the header is missing. Send
   `X-API-Key`, or clear that environment variable for a public demo.
6. CSRF 403 on forms: the session secret changed between instances. Keep the
   generated `SECRET_KEY` stable; do not regenerate it on every deploy.
7. The page loads slowly or shows a wake-up screen: the free tier spins down
   after idle time. Wait about a minute and retry.
8. Verify with real requests after the fix:
   ```bash
   curl -i https://cloudtaskops.onrender.com/health
   curl -i https://cloudtaskops.onrender.com/ready
   curl -i https://cloudtaskops.onrender.com/api/tasks
   ```

**Why this works:** Render builds the image, starts it with its own `PORT`, and
calls the health path. Each failure maps to one of those three stages. Full setup
steps are in [deployment](DEPLOYMENT.md).

---

## 8. Rollback

There is **no automated rollback** and CI never deploys, so rollback is a manual
Render action. Automatic deploys are off (`autoDeployTrigger: "off"` in
[`render.yaml`](../render.yaml)), so old commits do not trigger anything by
themselves.

1. Open the service in the Render Dashboard and select **Deploys**.
2. Find the most recent deploy with status **Live** that you know was good.
3. Open it and choose **Redeploy** (Render rebuilds that commit/image). This is
   the rollback: a manual redeploy of a previous successful image or commit.
4. Wait for the deploy status to return to **Live**, then verify:
   ```bash
   curl -i https://cloudtaskops.onrender.com/health
   curl -i https://cloudtaskops.onrender.com/ready
   curl -i https://cloudtaskops.onrender.com/api/tasks
   ```
5. If the bad change was in the repository and a new deploy could be triggered
   later, revert it in Git first:
   ```bash
   git revert <bad-commit>
   git push origin main
   ```
   This does **not** deploy anything by itself because auto-deploy is off; you
   must still deploy manually.
6. Record what was rolled back and why. Data created by the bad deploy is not
   restored: the free tier uses an ephemeral filesystem and SQLite.

**Why this works:** Render keeps the build for each deploy, so re-running a known
good one restores the previous code without needing a new build from your laptop.

---

## Escalation

If a procedure above does not fix the problem:

1. Capture the exact command, the exact error text and the observed status code.
2. Note the environment: local Python, Docker, CI job, Kubernetes or Render.
3. Check the links at the top of this page for the deeper guide, then open a
   private security advisory in GitHub if you suspect a security issue (see the
   [root security policy](../SECURITY.md)). Do not paste real secrets into an
   issue.

Remember: CI validates and scans only. It does not publish or deploy, so a red
or green check never changes what is running on Render.
