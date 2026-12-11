# Interview Guide — CloudTaskOps

**For:** Bikash Mandal · Cloud / DevOps / SRE / Platform / Software Engineering internships
**Including:** KubeNine DevOps Engineer Internship preparation

> How to use this file: read one section a day, say the answers out loud, then
> test yourself by covering the answer. Never memorise a sentence you cannot
> explain in your own words. Every answer below is written in simple English.

---

## A. 30-second self-introduction

> "My name is Bikash Mandal. I am a final-year B.Tech Computer Science student
> specialising in Artificial Intelligence and Machine Learning at Sri
> Venkateswara College of Engineering and Technology. I am building my
> foundation in cloud and DevOps, and I have created a project called
> CloudTaskOps: a Flask task manager with a REST API, a SQLite database, a
> Docker container, a GitHub Actions pipeline, Prometheus monitoring and
> optional Kubernetes and Terraform demonstrations. I have tested it locally —
> 87 tests pass with 94% coverage, and the app is deployed on Render — and I am
> now looking for an internship where
> I can learn from a real team and contribute to real infrastructure."

Tip: keep it to 4–5 sentences. Smile. Stop talking when you reach the last line.

## B. Two-minute project explanation

> "CloudTaskOps is a task management application I built to connect the tools I
> was learning into one real system. At the core is a Flask application with a
> SQLite database. It has a dashboard, task CRUD, priorities, deadlines,
> filters, statistics and a progress bar. The code is split into layers: routes
> handle HTTP, a service layer validates input and applies business rules, and
> a repository contains all the SQL with bound parameters.
>
> Around the app I added a complete REST API with health, readiness and metrics
> endpoints, plus consistent JSON error responses. I wrote 87 automated tests
> using pytest with an isolated temporary database for each test; coverage is
> 94%. The public deployment runs in read-only demonstration mode so visitors
> can browse but not change the sample data. The app ships in a multi-stage Docker image that runs as a non-root
> user, and a GitHub Actions workflow runs Ruff, tests, coverage, pip-audit, a
> Docker build, a container smoke test and a Trivy scan. I also added optional
> Minikube manifests, a Terraform VPC demonstration and a local Prometheus and
> Grafana stack. The next step is a real free Render deployment, which I have
> prepared but not yet performed."

## C. Five-minute technical demonstration

1. **0:00–0:30** — Show `README.md` and the Mermaid architecture diagram.
   Say: "Browser → Gunicorn → Flask → service → repository → SQLite."
2. **0:30–1:30** — Start the app (`python run.py`) and show the dashboard.
   Point out the summary cards, progress bar, theme toggle and sidebar.
3. **1:30–2:30** — Create a task through the form; show the success toast.
   Edit it, mark it complete, then delete it using the confirmation dialog.
   Mention CSRF tokens on every form.
4. **2:30–3:30** — Show `curl /api/tasks`, `curl /api/stats`, `POST` with JSON
   and a deliberate 400 with an invalid priority. Explain status codes.
5. **3:30–4:15** — Show `/health`, `/ready` and the first lines of `/metrics`.
   Explain that these are used by probes and Prometheus.
6. **4:15–5:00** — Run `pytest -q --cov=app` and show the result. Then show the
   Dockerfile's non-root user and the CI workflow job names.

Practice this until you can do it without looking at notes.

---

## D. 50 questions and answers

### Project architecture (1–3)

**1. What does CloudTaskOps do?**
It is a task manager with a dashboard and REST API. Users can create, view,
edit, delete and complete tasks, set priority and deadlines, and see statistics
like completion rate. It also demonstrates DevOps practices around the app.

**2. Explain the layers of your application.**
Routes handle HTTP requests and responses. The service layer validates input
and contains business rules. The repository builds SQL and talks to SQLite.
The database module manages connections. This separation means a change in HTTP
handling does not require changing SQL.

**3. Why did you use an application factory?**
`create_app()` builds a fresh Flask instance with a given configuration. Tests
can pass a temporary database path and disable CSRF, while production uses
environment variables. It avoids global shared state.

### Python and Flask (4–8)

**4. Why Flask instead of Django?**
Flask is lightweight and explicit, so I could see exactly how a request flows.
Django gives more features automatically but hides more of the HTTP layer. For a
learning project, visibility was more valuable.

**5. What is a blueprint?**
A blueprint is a collection of routes that can be registered on an app. I have
three: `web` for HTML, `api` for JSON, and `system` for health and metrics. It
keeps files organised.

**6. What is `g` in Flask?**
`g` is a request-local object. I store the SQLite connection in `g.db` so every
function in one request shares it, and close it in `teardown_appcontext`.

**7. What is a context processor?**
It injects variables into every template. I use it to make the CSRF token
available in all forms without passing it manually from every route.

**8. Why did you add type hints and docstrings?**
Type hints make the expected data shape clear and help editors catch mistakes.
Docstrings explain purpose so a new reader (including me in six months) can
understand the code quickly.

### REST APIs (9–13)

**9. What makes an API RESTful?**
Resources are addressed by URLs (`/api/tasks/7`), and HTTP methods express the
action: GET reads, POST creates, PUT updates, DELETE removes. Responses use
standard status codes and JSON.

**10. Difference between POST and PUT here?**
POST creates a new task and returns 201 with a `Location` header. PUT updates an
existing task and returns 200. In my implementation PUT is a partial update:
fields you omit keep their old values.

**11. What is a consistent response envelope?**
Every success has `{"success": true, "data": ...}` and every error has
`{"success": false, "error": {"code", "message", "details"}}`. Clients can
handle responses predictably.

**12. What does HTTP 415 mean and why use it?**
Unsupported Media Type. My API only accepts JSON bodies, so a form-encoded
request gets 415. This also blocks simple cross-site form CSRF.

**13. How do you document an API?**
I wrote `docs/API.md` with curl examples and `docs/openapi.yaml`, an OpenAPI
3.0 specification that tools can import to generate clients or docs.

### Databases (14–17)

**14. Why parameterised queries prevent SQL injection?**
With `WHERE id = ?` and a separate value list, the database driver sends SQL
and data separately. The database never treats user input as SQL code. A search
for `' OR 1=1 --` just becomes literal text.

**15. Why SQLite for this project?**
It needs no server, works on macOS and Linux, and is in Python's standard
library. It is perfect for a single-replica demo. It is not suitable for
multiple writers or durable free-tier hosting.

**16. How do you prevent duplicate sample data?**
`CREATE TABLE IF NOT EXISTS` plus a `COUNT(*)` check. Rows are inserted only
when the table is empty, so every application start is safe.

**17. How would you move to PostgreSQL?**
Keep the same service layer, replace the repository's SQL driver with
`psycopg`, read `DATABASE_URL`, and run migrations explicitly. The rest of the
application would barely change because SQL is isolated in one file.

### Linux commands (18–20)

**18. How do you find what is using a port?**
`lsof -i :5000` shows the process. Then stop it or choose another port with an
environment variable.

**19. How do you read application logs in a container?**
`docker logs -f cloudtaskops-app` streams stdout. My logs are one JSON object
per line, so I can search for `status` or `error_type`.

**20. What do `grep`, `tail` and `chmod` do?**
`grep` filters lines by pattern, `tail -f` follows new lines in a file, and
`chmod` changes file permissions. I use them constantly when debugging.

### Networking (21–23)

**21. What happens when you type a URL?**
DNS resolves the hostname to an IP, a TCP connection (and TLS for HTTPS) is
created, an HTTP request is sent, and the server returns a response. On Render,
the load balancer terminates TLS and forwards HTTP to my container.

**22. What is localhost and what is 0.0.0.0?**
`127.0.0.1` (localhost) means "this machine only". `0.0.0.0` means "listen on
all network interfaces", which a container must do to be reachable.

**23. What is a health check?**
A request to a special endpoint that proves the app is alive. Render and Docker
call `/health`; Kubernetes uses `/health` for liveness and `/ready` for
readiness. If it fails, traffic is not sent to that instance.

### Docker (24–28)

**24. Why multi-stage build?**
The builder installs dependencies into a virtual environment; the runtime stage
copies only that environment and the source. The final image has no pip cache
or build tools, so it is smaller and has fewer vulnerabilities.

**25. Why run as a non-root user?**
If an attacker exploits the app, they get the permissions of `appuser`, not
root. This limits damage. The Dockerfile creates `appuser` and switches with
`USER appuser`.

**26. How is data persisted?**
Docker Compose mounts a named volume `task-data` at `/app/instance`, where the
SQLite file lives. Removing the container does not remove the volume.

**27. How do ARM64 and AMD64 both work?**
The `python:3.12-slim` base image is published for both architectures, and all
my dependencies are either pure Python or provide wheels for both. I built and
tested on Apple Silicon (`linux/arm64`).

**28. What is a Docker health check?**
A command run periodically inside the container. Mine uses Python's
`urllib.request` to call `/health`; after a start period it marks the container
`healthy`. No curl is needed in the slim image.

### Kubernetes (29–33)

**29. What is a Deployment and what is a Service?**
A Deployment describes the desired pods (image, count, resources). A Service
gives those pods a stable IP and DNS name, because pod IPs change.

**30. What are liveness and readiness probes?**
Liveness asks "is this container stuck?" — if it fails, Kubernetes restarts it.
Readiness asks "can it serve traffic?" — if it fails, the pod is removed from
the Service endpoints.

**31. Why only one replica?**
SQLite is a local file on a `ReadWriteOnce` volume. Two replicas on different
nodes could not share it safely. Scaling needs a networked database.

**32. What does `securityContext` do here?**
It runs the container as a non-root numeric user, prevents privilege
escalation, makes the root filesystem read-only and drops all capabilities.

**33. How do you troubleshoot a pod?**
`kubectl get pods`, `kubectl describe pod` for events, then
`kubectl logs --tail=100`. Common causes are a missing image, a bad env var or
a failing probe.

### Git and GitHub (34–35)

**34. What does a good commit message look like?**
Short, imperative and specific: `feat: add deadline filter to task list`. One
logical change per commit. I do not fabricate history.

**35. How do you keep secrets out of Git?**
A `.gitignore` excludes `.env`, database files and secrets. `.env.example`
documents variable names with safe placeholders. I review `git status` before
staging.

### GitHub Actions and CI/CD (36–38)

**36. What does your pipeline do?**
On pull requests and pushes to main it checks out code, sets up Python,
installs pinned dependencies, runs Ruff format/lint checks, runs pytest with an
80% coverage gate, audits dependencies, builds the Docker image, smoke-tests
the container and runs a Trivy image scan.

**37. Why least-privilege permissions?**
The workflow declares `permissions: contents: read`. If the workflow token is
compromised, it cannot write to the repository or publish packages.

**38. Why is there no deploy step?**
Because deployment must be an explicit human decision with proper credentials.
The workflow only builds locally; `render.yaml` uses `autoDeployTrigger: off`.

### Terraform (39–40)

**39. Explain `init`, `validate`, `plan`, `apply`, `destroy`.**
`init` downloads providers, `validate` checks the configuration, `plan` shows
predicted changes, `apply` makes them, `destroy` removes what Terraform
created. Only `apply` and `destroy` change real infrastructure.

**40. Is your Terraform actually deployed?**
No. It is a demonstration. I ran `fmt -check` and `validate` only. I did not
supply AWS credentials or run `apply`, and no resource was created.

### AWS fundamentals (41–42)

**41. What does your Terraform create?**
A VPC, a public subnet, an internet gateway, a route table, a security group
with restricted SSH and app ports, and one EC2 instance with Amazon Linux 2023.

**42. What is a security group?**
A virtual firewall at the instance level. Mine allows SSH only from one
administrator CIDR and the app port only from an approved CIDR, with open
egress for package updates.

### Monitoring (43–45)

**43. Which metrics do you expose?**
Request count by method/endpoint/status, request latency histogram, error count
and process uptime, plus default Python/process metrics.

**44. What is `rate()` in PromQL and why does it need time?**
`rate()` calculates per-second change over a window such as `[5m]`. It needs at
least two samples, so panels are empty for the first minutes after startup.

**45. What is in your Grafana dashboard?**
Five panels: error rate, uptime, requests per second by status, p95 latency and
requests by endpoint. It is provisioned automatically from JSON.

### Security (46–47)

**46. Name five security controls in the project.**
Parameterised SQL, server-side validation, Jinja autoescaping plus CSP, CSRF
tokens with API-key support, secure headers and a request-size limit. Also
non-root containers and dependency/image scanning.

**47. Why is the default secret key a problem?**
It is public in the source code, so anyone could forge session cookies. It is
fine locally but must be replaced with a random `SECRET_KEY` before any shared
deployment.

### Cloud deployment (48)

**48. Why might your data disappear on Render free tier?**
Free services have an ephemeral filesystem and spin down after 15 minutes of
inactivity. Any file, including SQLite's database file, is lost on restart or
redeploy. A database service such as PostgreSQL is the durable solution. My
live service is <https://cloudtaskops.onrender.com> and I verified `/`,
`/health`, `/ready`, `/api/stats` and `/metrics` with real curl requests. It
runs with `DEMO_MODE=true`, so it is read-only; local development keeps full
CRUD.

### Troubleshooting (49–50)

**49. A container starts and immediately exits. What do you do?**
Run `docker logs <container>` first. Look for Python exceptions, missing
environment variables or a port conflict. Then reproduce with a simpler
command and change only one thing.

**50. `/health` returns 503. What do you check?**
Check that `/health` actually returns 200 locally, then verify the database
path is writable inside the container, check the container's port mapping and
read structured logs for `health_check_failed`.

---

## E. Common HR interview questions

- **"Tell me about yourself."** Use the 30-second introduction. Do not list
  every technology; give the arc: student → project → internship goal.
- **"Why should we hire a beginner?"** Be honest: "I may not have production
  experience, but I have built and tested an end-to-end system, I document what
  I do, and I am fast at learning from feedback."
- **"What is your greatest weakness?"** Pick something real and fixed: "I used
  to write everything in one file. This project taught me to separate routes,
  services and repositories."
- **"Where do you see yourself in a year?"** "Working as a DevOps or platform
  engineer on a team, owning small pieces of infrastructure and gradually
  taking on more responsibility."
- **"Are you comfortable with on-call/rotations?"** Say you understand the
  responsibility and want to learn good incident practice.
- **"Do you have any questions?"** Ask: "How do you onboard interns?" and
  "What does a typical first-month project look like?"

## F. Practical troubleshooting scenarios (say your steps out loud)

1. **CI fails only on Python 3.13 but passes on 3.12.** Run the same pytest
   command locally with 3.13 if available; read the failure; check pinned
   dependency compatibility; fix code, not the test.
2. **Prometheus target is DOWN.** Check `curl localhost:9090/api/v1/targets`,
   read `lastError`, confirm the app is on port 8000 and that
   `extra_hosts: host.docker.internal:host-gateway` exists on Linux.
3. **Every form POST returns 403.** The CSRF token is missing or the session
   secret changed. Reload the page, check the hidden input, keep a stable
   `SECRET_KEY`.
4. **`terraform plan` wants to recreate the instance.** Never apply blindly;
   read the diff, understand which attribute forces replacement, and confirm
   with a teammate.
5. **A user reports "the app is slow".** Look at the latency histogram, check
   `duration_ms` in logs, then measure the database query. Do not guess.

## G. KubeNine-specific preparation

KubeNine is a Kubernetes-oriented training/company, so expect questions about
containers and clusters even in a DevOps internship interview.

- Be ready to whiteboard: pod → Deployment → ReplicaSet → Service → Ingress.
- Explain why readiness and liveness are different, with an example of each
  failing.
- Explain why a SQLite app cannot scale horizontally and what you would change.
- Know what `ConfigMap` and `Secret` do and why base64 is **not** encryption.
- Know what a PVC needs: a StorageClass, an access mode and a claim.
- Practise these commands until they are automatic:
  `kubectl get pods -n cloudtaskops`, `kubectl describe pod <name>`,
  `kubectl logs <name> --tail=100`, `kubectl exec -it <name> -- sh`,
  `kubectl port-forward svc/cloudtaskops 8080:80`, `kubectl apply -k k8s/`.
- Explain your security context: non-root, read-only root filesystem, dropped
  capabilities and resource limits.
- If asked "have you used a managed cluster?", answer honestly: "No, I used
  Minikube locally and prepared manifests; I have not created a paid cluster."

## H. Questions an interviewer may ask about AI-generated code

Be direct. Do not deny using tools; show that you understand and verified the
result.

- **"Did AI write this code?"** "I used AI as a learning assistant to draft and
  explain parts of it. I then ran it, wrote and ran the tests, fixed failures,
  built the container and verified each component myself."
- **"How do you know you understand it?"** "I can explain any file, and I made
  real changes when tests failed — for example, I changed the web routes to
  return a real 404 and switched to one Gunicorn worker so metrics are
  consistent."
- **"What did you fix yourself?"** Give a concrete example from
  `FINAL_VERIFICATION_REPORT.md`, such as fixing lint errors, a test that
  needed schema initialisation, or the multi-worker metrics issue.
- **"What would you change if you rewrote it?"** "Add PostgreSQL and real
  authentication, and generate the API client from the OpenAPI spec."
- **"How do you avoid Blindly trusting generated code?"** "I check every
  command, read the docs, run tests, and never claim a result I did not observe.
  I also keep a written verification report."

## I. Final checklist before the interview

- [ ] Can you explain all 50 answers without reading them?
- [ ] Can you run the app and the five-minute demo from memory?
- [ ] Have you read `docs/ARCHITECTURE.md` and `docs/DEPLOYMENT.md` once?
- [ ] Do you know your actual test count and coverage from the report?
- [ ] Are you ready to say "I have not done that yet" honestly?

## J. Real incidents from this project — how to explain them

These actually happened. Use them as concrete stories when an interviewer asks
about debugging, CI/CD or deployment experience.

### The GitHub Actions failure

> "My first CI run passed lint, tests on Python 3.12 and 3.13, the Docker build
> and the container smoke test, but the Trivy image scan failed. I opened the
> failed log with `gh run view --log-failed` and found 9 HIGH vulnerabilities in
> the Debian base OS — glibc, OpenSSL and zstd — plus one HIGH for setuptools.
> I patched the base image with `apt-get upgrade` in the runtime stage and
> removed an unused base setuptools install. The last finding was a false
> positive: Trivy was reading a stale third-party SBOM file called
> `bom.cdx.json` shipped by pip, which listed setuptools 70.3.0 even though it
> was not installed. I removed that metadata file, rebuilt the image, ran Trivy
> locally until it exited 0, pushed the fix and watched the next GitHub Actions
> run pass. I also upgraded the action versions to remove Node 20 deprecation
> warnings."

Key lesson to say out loud: **read the failing step's log before changing code,
and verify a fix locally before pushing.**

### The public demo write problem

> "After the Render deployment I tested the live API and found that POST and
> DELETE still reached the handlers, which is unsafe for a public sample-data
> site. I added a read-only guard in `before_request` that rejects every state
> changing HTTP method with 403 when `DEMO_MODE=true`. I hid the mutation
> controls in the UI and added tests proving all web and API mutation routes
> return 403, including when an API key is supplied. Local development defaults
> to `DEMO_MODE=false`, so full CRUD still works."

### The Render deployment

> "I connected the GitHub repository to Render as a free Docker web service
> using `render.yaml`, with `/health` as the health check and automatic deploys
> turned off. I verified the live URL with curl: the dashboard returned 200,
> `/health` and `/ready` reported the database was OK, `/api/stats` returned the
> sample statistics and `/metrics` exposed Prometheus data. The response headers
> included CSP, HSTS and no-sniff, confirming the proxy settings worked. I also
> checked the official free-tier docs so I could explain spin-down, ephemeral
> storage and why SQLite data is not durable."

### Questions they may ask about these stories

- **"How did you know it was a false positive?"** "I checked the installed
  packages inside the image and setuptools was not there. The JSON Trivy report
  showed `AnalyzedBy: sbom`, and debug logs pointed at pip's `bom.cdx.json`."
- **"Why not just add an ignore rule?"** "That would hide the finding without
  fixing the cause. I removed the stale metadata so Trivy scanned only real
  packages, and the security check stayed enabled with `exit-code: 1`."
- **"Did you deploy automatically?"** "No. `autoDeployTrigger: off` means each
  deploy is a manual decision. I verified CI first, then redeployed."
- **"Why make the demo read-only instead of adding login?"** "Authentication was
  out of scope for this portfolio project. A server-side read-only flag is a
  simple, honest control that protects all routes at once."
