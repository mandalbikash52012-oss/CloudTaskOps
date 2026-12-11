# Beginner Guide — CloudTaskOps

**Assume zero professional experience.** This guide explains what every file
does, what each tool is, how a request travels to the database, and what common
terminal commands mean. Read it with the project open in VS Code.

---

## 1. What each technology does (in plain English)

| Technology | Simple explanation |
|------------|--------------------|
| Python | The programming language. It is the "brain" that decides what happens. |
| Flask | A small web framework. It listens for web requests and calls your Python code. |
| Gunicorn | A production server that runs Flask. Flask's own server is only for development. |
| HTML | The structure of the page (headings, buttons, tables). |
| CSS | How the page looks (colours, spacing, layout, dark theme). |
| JavaScript | Small extras after the page loads: theme toggle, dialogs, instant search. |
| SQLite | A database stored in one file on disk. No separate server needed. |
| SQL | The language used to ask the database for data. |
| REST API | A way for programs to talk to the app using URLs and HTTP methods. |
| JSON | A text format for data that both humans and programs can read. |
| Docker | Packages the app and its dependencies into a portable "container". |
| Docker Compose | Starts several containers with one command and one YAML file. |
| GitHub Actions | A robot that runs checks automatically when you push code. |
| pytest | A tool that runs small test functions and reports pass/fail. |
| Ruff | Checks formatting and common mistakes in Python code. |
| Prometheus | Stores numbers (metrics) over time and answers questions about them. |
| Grafana | Draws graphs from Prometheus data. |
| Kubernetes | Runs containers on machines, restarts them and gives them stable addresses. |
| Minikube | A tiny Kubernetes cluster on your own Mac. |
| Terraform | Writes cloud infrastructure as text so it can be reviewed and repeated. |
| Render | A company that hosts web apps; we prepared a free-tier setup. |

---

## 2. What each file does

### Top-level files

| File | Purpose |
|------|---------|
| `run.py` | Starts Flask for local development. Run `python run.py`. |
| `wsgi.py` | The entry point Gunicorn uses in production (`wsgi:app`). |
| `requirements.txt` | The exact runtime package versions to install. |
| `requirements-dev.txt` | Extra packages needed only for testing and linting. |
| `pyproject.toml` | Settings for Ruff, pytest and coverage. |
| `Dockerfile` | Recipe to build the container image. |
| `docker-compose.yml` | Starts the app container with a persistent volume. |
| `.dockerignore` | Files Docker should not copy into the image. |
| `.gitignore` | Files Git should never track (secrets, databases, caches). |
| `.env.example` | A template showing which environment variables exist. |
| `render.yaml` | Tells Render how to create the free web service. |
| `README.md` | The main project documentation. |
| `SECURITY.md` | Security controls and responsible disclosure. |
| `CONTRIBUTING.md` | Rules for people who want to help. |
| `CHANGELOG.md` | What changed in each version. |
| `LICENSE` | Legal permission (MIT: you may use and modify it). |
| `IMPLEMENTATION_PLAN.md` | The phase-by-phase plan used to build the project. |
| `GIT_WORKFLOW.md` | Suggested honest commit messages. |
| `INTERVIEW_GUIDE.md` | 50 questions and answers plus presentation scripts. |
| `RESUME_PROJECT.md` | Ready-to-use resume bullet points. |
| `BEGINNER_GUIDE.md` | This file. |
| `FINAL_VERIFICATION_REPORT.md` | Exactly what was tested and observed. |
| `MANUAL_STEPS_CHECKLIST.md` | Things only you can do (GitHub, Render, screenshots). |

### Inside `app/`

| File | Purpose |
|------|---------|
| `__init__.py` | `create_app()` — builds and configures the Flask app. |
| `config.py` | Reads environment variables and sets defaults. |
| `errors.py` | Turns errors into friendly JSON or HTML responses. |
| `health.py` | The `/health`, `/ready` and `/metrics` endpoints. |
| `logging_config.py` | Formats logs as one JSON object per line. |
| `metrics.py` | Defines the Prometheus counters and histograms. |
| `middleware.py` | Runs before/after every request: CSRF, API key, headers, timing. |
| `api/routes.py` | All `/api/...` endpoints. |
| `web/routes.py` | The HTML pages and form submissions. |
| `db/database.py` | Opens SQLite, creates tables, inserts sample data, closes connections. |
| `models/task.py` | The `Task` object and all SQL (the "repository"). |
| `services/task_service.py` | Business rules: "get the task or raise 404". |
| `services/validation.py` | Checks that input is correct before it reaches SQL. |
| `templates/base.html` | Shared layout: sidebar, top bar, footer. |
| `templates/index.html` | Dashboard, cards, filters, task table, dialogs. |
| `templates/error.html` | Friendly error page. |
| `static/css/styles.css` | All styling, including dark mode. |
| `static/js/app.js` | Theme toggle, dialogs, toasts, instant search. |

### Inside `tests/`

Each `test_*.py` file checks one area. `conftest.py` gives every test a fresh
temporary database, so tests never interfere with each other or your real data.

### Other folders

- `docs/` — detailed guides (architecture, API, deployment, troubleshooting).
- `k8s/` — Kubernetes YAML files.
- `terraform/` — demonstration AWS infrastructure code.
- `monitoring/` — Prometheus and Grafana configuration.
- `.github/workflows/ci.yml` — the CI pipeline.

---

## 3. How the application works, step by step

1. You type `http://127.0.0.1:5000/` in a browser.
2. Flask receives the request and runs `before_request` in `middleware.py`.
   It starts a timer and checks security rules.
3. Flask looks at the URL and finds the matching route in `web/routes.py`.
4. The route calls `TaskService`, which asks `validation.py` to check filters.
5. The service calls `TaskRepository` in `models/task.py`.
6. The repository builds SQL with `?` placeholders and asks `get_db()` in
   `db/database.py` for the SQLite connection.
7. SQLite returns rows; the repository turns them into `Task` objects.
8. `render_template("index.html", ...)` fills the HTML template with data.
9. After the response is built, `after_request` records metrics, writes a log
   line and adds security headers.
10. At the end of the request, `close_db()` closes the connection.

### How a form submission reaches the database

`POST /tasks` → CSRF check → `service.create_task(request.form)` →
`validate_task_payload()` → `repository.create()` → `INSERT ... VALUES (?, ?, ...)`
→ `commit()` → flash message → redirect to `/tasks`.

### How the API differs

`POST /api/tasks` uses JSON instead of a form. It requires
`Content-Type: application/json`, returns HTTP 201 and a `Location` header, and
never renders HTML.

---

## 4. How Docker works (simple version)

1. `Dockerfile` starts from `python:3.12-slim` (a small Linux with Python).
2. Stage 1 creates a virtual environment and installs requirements.
3. Stage 2 copies only that environment and the app files, creates `appuser`,
   sets the health check and starts Gunicorn.
4. `docker build -t cloudtaskops:local .` turns the recipe into an image.
5. `docker run` starts a container (a running instance of the image).
6. Docker Compose adds a named volume so the database file survives container
   replacement.

The app listens on port 8000 inside the container. `-p 8000:8000` maps your
Mac's port 8000 to the container's port 8000.

## 5. How the CI/CD pipeline works

When you push to GitHub, Actions creates a temporary Linux computer:

1. It copies your repository (`checkout`).
2. It installs Python and your pinned packages.
3. It runs Ruff (style) and pytest (behaviour) with a coverage gate.
4. It audits dependencies with pip-audit.
5. It builds the Docker image and runs it, calling `/health` to prove it works.
6. It scans the image with Trivy for known vulnerabilities.

If any step fails, the pull request is marked red. Deployment is deliberately
absent — you do that manually when ready.

## 6. How deployment works

The `render.yaml` file is a blueprint: it says "make one free Docker web
service, use this health endpoint, set these environment variables". You create
the service in the Render dashboard yourself. Render builds the image from your
GitHub repository, starts Gunicorn on the port it gives you (`PORT`), and
provides an `onrender.com` URL.

**Important:** free services sleep after 15 minutes of no traffic and their
filesystem is temporary, so SQLite data resets. That is expected, not a bug.

## 7. How monitoring works

The app keeps counters in memory. `/metrics` prints them as text. Prometheus
visits that URL every 15 seconds and stores the numbers. Grafana asks Prometheus
questions using PromQL and draws graphs. Alerts are rules that become "firing"
when a condition stays true for a set time.

---

## 8. Common errors and how to fix them

| Error message | Meaning | What to do |
|---------------|---------|------------|
| `ModuleNotFoundError: No module named flask` | Wrong Python environment. | Activate `.venv` and install requirements. |
| `Address already in use` | Another program uses the port. | `lsof -i :5000`, stop it, or use `PORT=5001`. |
| `403 CSRF token is missing` | Form has no valid token. | Reload the page and submit again. |
| `400 Please correct the highlighted fields` | Validation failed. | Read `error.details` for the exact field. |
| `404 not_found` | Task does not exist. | Check the id from `GET /api/tasks`. |
| `413` | Body too large. | Keep requests under 1 MiB. |
| `503 unhealthy` | Database check failed. | Check `DATABASE_PATH` and logs. |
| `ImagePullBackOff` (Kubernetes) | Image missing in Minikube. | `minikube image load cloudtaskops:local`. |
| Prometheus target DOWN | App not reachable. | Check port 8000 and `extra_hosts`. |

---

## 9. Terminal commands translated

| Command | In English |
|---------|------------|
| `git clone https://github.com/mandalbikash52012-oss/CloudTaskOps.git && cd CloudTaskOps` | Get the code and move into the project folder. |
| `ls -la` | List files, including hidden ones. |
| `python3 -m venv .venv` | Create a private Python environment. |
| `source .venv/bin/activate` | Start using that environment. |
| `python -m pip install -r requirements.txt` | Install the listed packages. |
| `python run.py` | Start the local server. |
| `curl -s URL` | Fetch a URL and print the response. |
| `docker compose up -d --build` | Build and start containers in the background. |
| `docker compose logs -f app` | Follow the app's logs. |
| `docker compose down` | Stop and remove containers. |
| `pytest -q` | Run all tests quietly. |
| `ruff check app` | Look for Python mistakes. |
| `ruff format app` | Auto-format Python code. |
| `git status --short` | Show changed files. |
| `git add .` | Stage all changes for the next commit. |
| `git commit -m "..."` | Save a snapshot with a message. |
| `kubectl get pods -n cloudtaskops` | List pods in the namespace. |
| `kubectl logs <pod>` | Print a pod's logs. |
| `terraform validate` | Check Terraform syntax. |
| `terraform plan` | Preview infrastructure changes (no changes made). |

---

## 10. Small practical exercises

Do these one at a time. After each, run the tests again.

1. **Change the brand colour.** In `styles.css`, change `--primary` and
   reload the page. Learn how CSS variables work.
2. **Add a field rule.** In `validation.py`, change the title limit from 120 to
   80. Add a test that a 90-character title is rejected.
3. **Add a new sort option.** Add a `short_title` entry to `SORT_CLAUSES` in
   `models/task.py` and to `SORTS` in `validation.py`. Update the API docs.
4. **Change the sample data.** Edit `_sample_tasks()` in `db/database.py`,
   delete `instance/cloudtaskops.db`, and restart the app.
5. **Break and fix a test.** Change an expected status code in a test, watch it
   fail, read the traceback, then restore it.
6. **Add a metric.** Add a `Counter` in `metrics.py`, increment it in a route,
   and find it on `/metrics`.
7. **Inspect the container.** Run `docker exec -it cloudtaskops-app sh` and
   look inside. Type `exit` to leave.
8. **Explain a file out loud.** Pick `app/errors.py` and explain every line to
   an imaginary interviewer without looking at this guide.

---

## 11. How to know you are learning

You are ready for an interview when you can:

- run the whole project from a clean folder without copying commands blindly;
- predict what a failing test is telling you before reading the fix;
- explain why each file exists;
- change one small thing and re-run the relevant check;
- say "I have not done that yet" without inventing an answer.
