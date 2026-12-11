# Resume project content — CloudTaskOps

Use only the verified content below. Replace placeholders with your real links
after you create the repository and deploy. Do not add numbers, users or results
that were not actually measured.

---

## Professional project title

**CloudTaskOps — Cloud-Native Task Management and DevOps Monitoring Platform**

## Concise project description

A full-stack Flask application with a REST API and SQLite database, packaged
with a production Docker image, GitHub Actions CI/CD, automated tests,
Prometheus monitoring and optional Kubernetes and Terraform demonstrations.

## ATS-friendly project bullet points

- Developed a modular Flask task-management application with CRUD operations,
  server-side validation, search/filter/sort, a responsive light/dark dashboard
  and a documented REST API with health, readiness and Prometheus metrics
  endpoints.
- Built an isolated SQLite data layer using parameterised queries and a
  service/repository architecture, then verified 87 automated pytest tests with
  94.4% statement coverage on macOS ARM64.
- Containerised the application using a multi-stage, non-root Docker image with
  health checks and Docker Compose persistence, and added a GitHub Actions
  pipeline for Ruff linting, pytest coverage, pip-audit, image build, container
  smoke testing and Trivy scanning.
- Deployed the Docker image to a free Render web service with a health check,
  environment-based configuration and verified live HTTP responses; enforced a
  read-only public demonstration mode that rejects all mutation requests with
  HTTP 403 while preserving full local CRUD functionality.
- Added optional Minikube manifests with liveness/readiness probes and a
  restricted security context, a Terraform VPC/EC2 demonstration validated with
  `terraform validate`, and a local Prometheus/Grafana stack verified with
  `promtool`.

## Relevant technical skills

**Languages:** Python 3.12+, SQL, HTML5, CSS3, JavaScript
**Frameworks & libraries:** Flask, Gunicorn, pytest, Ruff, prometheus-client
**Cloud & DevOps:** Docker, Docker Compose, GitHub Actions, Kubernetes
(Minikube), Helm, Terraform, AWS fundamentals, Render
**Databases:** SQLite, PostgreSQL concepts (future migration planned)
**Monitoring & security:** Prometheus, Grafana, pip-audit, Trivy, CSRF, secure
HTTP headers, non-root containers
**Practices:** REST API design, CI/CD, infrastructure as code, structured
logging, unit and integration testing, technical documentation

## Links

- GitHub repository: <https://github.com/mandalbikash52012-oss/CloudTaskOps>
- Live deployment (read-only demo): <https://cloudtaskops.onrender.com>

## LinkedIn project description

I built CloudTaskOps, a cloud-native task management and DevOps monitoring
platform, to bring together the tools I was learning into one working system.
The application uses Flask, SQLite and a modern responsive dashboard, and
exposes a documented REST API with health, readiness and Prometheus metrics
endpoints. I added 87 automated tests with 94% coverage, a multi-stage non-root
Docker image, a GitHub Actions pipeline with dependency and container security
scanning, optional Kubernetes and Terraform demonstrations, a local
Prometheus/Grafana dashboard, and a verified free Render deployment in read-only
public demonstration mode. The project taught me how application code,
testing, containers, CI/CD and observability fit together — and how to explain
and troubleshoot each layer. I am now looking for an internship where I can
apply and extend these skills with a real team.

---

## Honest usage notes

- Do not write "improved performance by X%" — no such measurement was made.
- Do not write "used by N users" — the project has only demonstration data.
- The live URL and green CI badge above were verified on 2026-12-11; do not add
  new claims without verifying them first.
- Do not list paid cloud resources as deployed — Terraform was only validated.
