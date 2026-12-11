# Git workflow and suggested commits

No commit history is fabricated in this repository. The table below suggests
honest, meaningful commits you can make locally as you work through the phases.
Make each commit only after you have actually completed and verified that phase.

## Initial setup

```bash
cd /Users/bikashmandal/cloudtaskops
git init
git add .gitignore .env.example LICENSE README.md IMPLEMENTATION_PLAN.md
git commit -m "chore: initialise CloudTaskOps project structure"
```

## Suggested phase commits

| Phase | Suggested commit message | What should be true before committing |
|-------|--------------------------|----------------------------------------|
| 1 | `feat: add Flask application factory and SQLite task layer` | App starts; tasks can be created, read, updated and deleted. |
| 2 | `feat: add responsive dashboard with themes and progress tracking` | `/` and `/tasks` render correctly on desktop and mobile. |
| 3 | `test: add automated tests with 80%+ coverage` | `pytest --cov=app` passes and coverage is reported honestly. |
| 4 | `build: add multi-stage non-root Docker image and compose stack` | Image builds; `/health` and `/ready` pass inside the container. |
| 5 | `ci: add GitHub Actions pipeline with lint, tests and security scans` | Workflow YAML is valid; all local equivalents of its steps pass. |
| 6 | `docs: add verified Render deployment guide` | Official Render docs were checked; no deployment was performed. |
| 7a | `feat: add Prometheus metrics and local Grafana dashboard` | `/metrics` works; dashboard JSON imports without errors. |
| 7b | `deploy: add optional Minikube manifests` | `kubectl apply --dry-run=client` passes. |
| 7c | `docs: add Terraform VPC and EC2 demonstration` | `terraform fmt -check` and `terraform validate` pass; nothing applied. |
| 8 | `docs: add README, interview guide and beginner guide` | Documentation matches implemented behaviour. |
| Final | `docs: record verification results and manual deployment checklist` | Reports contain only observed results. |

## Branching suggestion

```bash
git checkout -b feature/phase-1-app
git add app/ requirements.txt pyproject.toml
git commit -m "feat: add Flask application factory and SQLite task layer"
git checkout main
git merge feature/phase-1-app
```

## Before pushing

```bash
git status --short          # confirm no .env, *.db or secret files are staged
ruff format --check app tests run.py wsgi.py
ruff check app tests run.py wsgi.py
python -m pytest --cov=app --cov-fail-under=80
```

Pushing to GitHub and creating a remote repository are **manual steps** and are
not performed automatically. See `MANUAL_STEPS_CHECKLIST.md`.
