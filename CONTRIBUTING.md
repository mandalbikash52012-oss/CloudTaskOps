# Contributing to CloudTaskOps

Thank you for your interest in improving this learning project. Contributions
are welcome, but please keep changes small, explain your reasoning and respect
the project's goal of being readable for beginners.

## Ground rules

- Be respectful and constructive.
- Never commit secrets, tokens, `.env` files, database files or Terraform state.
- Do not add paid third-party services or credentials.
- Keep the code compatible with Python 3.12+ on macOS, Linux and Render.
- Prefer clarity over cleverness. Add a short docstring to new modules.

## Development setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
python run.py            # http://127.0.0.1:5000
```

## Before opening a pull request

Run the same checks CI runs:

```bash
ruff format --check app tests run.py wsgi.py
ruff check app tests run.py wsgi.py
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=90
docker build -t cloudtaskops:local .
```

All checks must pass. Add tests for any behavioural change.

## Commit and pull-request style

- Use imperative commit messages: `Add deadline filter to task list`.
- One logical change per commit. Suggested phase commits are listed in
  `GIT_WORKFLOW.md`.
- In the PR description, state **what changed**, **why**, **how you verified it**
  and **what you did not change**.

## Reporting bugs

Use the bug report issue template. Include reproduction steps, environment and
redacted logs. See `SECURITY.md` for private vulnerability reporting.

## License

By contributing you agree that your contribution is licensed under the MIT
License in `LICENSE`.
