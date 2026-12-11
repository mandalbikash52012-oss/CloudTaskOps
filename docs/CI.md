# CI — CloudTaskOps

The GitHub Actions workflow in [`.github/workflows/ci.yml`](../.github/workflows/ci.yml)
validates the project on every push to `main` and on every pull request targeting
`main`. **It validates only. It never publishes, releases or deploys anything.**
Deployment remains a deliberate manual action described in
[DEPLOYMENT.md](DEPLOYMENT.md).

This document explains what CI checks, how to read its results, and the exact
procedure for updating pinned action versions.

## Pipeline overview

```mermaid
flowchart TB
    T["Push or pull request to main<br/>concurrency cancels duplicate runs"]

    subgraph J1["Job 1: lint-and-test (matrix Python 3.12 / 3.13)"]
        direction TB
        A1["Checkout + setup Python"] --> A2["Ruff format --check + Ruff check"]
        A2 --> A3["pytest with --cov-fail-under=90"]
        A3 --> A4["pip-audit"]
        A4 --> A5["Upload coverage.xml,<br/>pytest-results.xml, pip-audit.json"]
    end

    subgraph J2["Job 2: secrets"]
        direction TB
        B1["Checkout with full history"] --> B2["gitleaks scan"]
    end

    subgraph J3["Job 3: container (needs Job 1 and Job 2)"]
        direction TB
        C1["Build image with load: true<br/>never pushed"] --> C2["Smoke test /health, /ready, /api/stats"]
        C2 --> C3["Trivy gate: fail on HIGH or CRITICAL"]
        C3 --> C4["Syft CycloneDX SBOM"]
        C4 --> C5["Upload trivy-results.json<br/>and cloudtaskops.cdx.json"]
    end

    T --> J1
    T --> J2
    J1 --> J3
    J2 --> J3
    J3 --> Done["All checks green:<br/>code validated, nothing deployed"]
```

## Workflow rules

| Rule | Value | Why it matters |
|------|-------|----------------|
| Triggers | `push` and `pull_request` on `main` | Every proposed change is checked before and after merge. |
| Permissions | `contents: read` only | The workflow cannot write to the repository; the blast radius of a compromised step is small. |
| Concurrency | `group: ci-${{ github.ref }}`, `cancel-in-progress: true` | Pushing again to the same branch cancels the older duplicate run and saves runner time. |
| Job timeouts | 15 / 10 / 25 minutes | A hung job fails instead of consuming the runner indefinitely. |
| Deployment | None | There is no deploy step and no publish step. See the comment at the end of the workflow. |

## The three jobs

### 1. `lint-and-test` — Python 3.12 and 3.13

Runs as a matrix with `fail-fast: false`, so both versions report even if one
fails. Steps: check out source, set up Python with pip caching, install the
pinned requirements, check formatting with `ruff format --check`, lint with
`ruff check`, run pytest with coverage and a **90% coverage gate**, and run
`pip-audit` against the runtime requirements. Reports are uploaded even when a
previous step failed (`if: always()`), so a failing run still leaves evidence.

### 2. `secrets` — scan for committed secrets

Checks out the full history (`fetch-depth: 0`) so gitleaks can inspect past
commits as well as the current tree. The configuration in
[`.gitleaks.toml`](../.gitleaks.toml) keeps the default rule set and adds only
narrow, exact-match allowlist entries for illustrative local curl commands in
documentation. No real secret is allowlisted.

### 3. `container` — build, smoke test, scan, describe

Starts only after both previous jobs succeed. It builds the image with
`load: true` and the local tag `cloudtaskops:ci`; the image is **never pushed**.
Then it starts the container, waits up to 30 seconds for `/health`, checks
`/ready` and `/api/stats`, prints the container user, inspects the Docker health
status, and removes the container. Trivy scans the image and fails the job on
HIGH or CRITICAL findings (`ignore-unfixed: true` keeps the gate actionable).
Finally Syft generates a CycloneDX SBOM of the image. Both security reports are
uploaded with `if: always()`.

The container job tests the Linux image produced by CI. Local verification of
this project was done on macOS/arm64; an amd64 build was **not** built or tested
locally, and the multi-architecture base-image tags in the `Dockerfile` are not
proof of such a test.

## Artifacts

Artifacts are retained for 7 days.

| Artifact | Files | From job |
|----------|-------|----------|
| `reports-python-3.12` | `coverage.xml`, `pytest-results.xml`, `pip-audit.json` | `lint-and-test` (3.12) |
| `reports-python-3.13` | `coverage.xml`, `pytest-results.xml`, `pip-audit.json` | `lint-and-test` (3.13) |
| `reports-container` | `trivy-results.json`, `cloudtaskops.cdx.json` | `container` |

## Pinned actions

Every `uses:` entry is pinned to a full 40-character commit SHA with a human
readable `# vX.Y.Z` comment. Pinning prevents a moved tag from silently changing
what CI executes; the comment tells a reader which release the SHA represents.

| Action | Pinned SHA | Comment |
|--------|------------|---------|
| `actions/checkout` | `3d3c42e5aac5ba805825da76410c181273ba90b1` | `# v7.0.1` |
| `actions/setup-python` | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` | `# v7.1.0` |
| `actions/upload-artifact` | `cf430e030ddbb5b0abf93d22962f4752f3646cd9` | `# v7.0.2` |
| `gitleaks/gitleaks-action` | `e0c47f4f8be36e29cdc102c57e68cb5cbf0e8d1e` | `# v3.0.0` |
| `docker/setup-buildx-action` | `f87e5991a6d7451dcb8d9637bfbc97413f497069` | `# v4.4.1` |
| `docker/build-push-action` | `c3c9e263c25d99ce0380d002d59b67737d91b0dc` | `# v7.4.0` |
| `aquasecurity/trivy-action` | `a9c7b0f06e461e9d4b4d1711f154ee024b8d7ab8` | `# v0.36.0` |
| `anchore/sbom-action` | `cbc38865ddc58538a945a03d89c790e960422bf2` | `# v0.24.4` |

## Exact procedure for updating a pinned action SHA

Do this for one action at a time so a failure is easy to attribute. The example
uses `actions/checkout` and a target tag `vX.Y.Z`; substitute the real owner,
repository and tag.

### 1. Look up the tag's commit SHA with the GitHub API

Use the `git/ref/tags/<tag>` endpoint:

```bash
curl -fsSL https://api.github.com/repos/actions/checkout/git/ref/tags/vX.Y.Z \
  | jq -r '.object.type, .object.sha'
```

Read `.object.type`:

- If it is `commit`, the tag is lightweight and `.object.sha` is the commit SHA
  to pin.
- If it is `tag`, the tag is annotated and `.object.sha` points at a tag object.
  Resolve it once more to reach the commit:

```bash
TAG_OBJECT_SHA=$(curl -fsSL \
  https://api.github.com/repos/actions/checkout/git/ref/tags/vX.Y.Z \
  | jq -r '.object.sha')

curl -fsSL \
  "https://api.github.com/repos/actions/checkout/git/tags/$TAG_OBJECT_SHA" \
  | jq -r '.object.type, .object.sha'
```

Use the SHA from the second response when its `.object.type` is `commit`. Skipping
this step would pin the tag object rather than the commit that CI should run.

### 2. Replace the SHA and the version comment

In [`.github/workflows/ci.yml`](../.github/workflows/ci.yml), change the line

```yaml
uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
```

to

```yaml
uses: actions/checkout@<new-full-commit-sha> # vX.Y.Z
```

Both parts must change together: a new SHA with an old comment is misleading,
and a new comment with an old SHA is worse. Some actions appear more than once
(`actions/checkout` three times, `actions/upload-artifact` twice); update every
occurrence of the same action consistently. Do not change any other part of the
workflow in the same edit.

### 3. Parse the YAML locally

A malformed workflow fails before any job runs, so check the file locally. With
Ruby's standard library, which needs no extra package:

```bash
ruby -e "require 'yaml'; YAML.load_file('.github/workflows/ci.yml'); puts 'YAML OK'"
```

Or with Python and PyYAML (install `pyyaml` into your local virtual environment
if it is not already present):

```bash
.venv/bin/python -c "import yaml; yaml.safe_load(open('.github/workflows/ci.yml')); print('YAML OK')"
```

### 4. Run the local checks and tests

With the project virtual environment activated, mirror the checks CI runs:

```bash
ruff format --check app tests run.py wsgi.py
ruff check app tests run.py wsgi.py
python -m pytest -q
python -m pytest -q --cov=app --cov-fail-under=90
```

All of these should pass before you open a pull request. An action upgrade can
change behaviour, so do not assume it is harmless.

### 5. Open a pull request and observe CI

Open a PR against `main` and watch
[the Actions page](https://github.com/mandalbikash52012-oss/CloudTaskOps/actions).
Confirm that all three jobs are green on both Python versions, check the
uploaded artifacts if a step needs investigation, and read the Trivy summary in
the container job log. Do not merge with a red or cancelled run. Remember that a
green run means the code and image passed validation — it still does not deploy
anything.

## Verification snapshot

Locally verified on 2026-12-11: 91 tests pass, 94.6% branch coverage, Ruff is
clean, `pip-audit` is clean, Trivy reports 0 HIGH/CRITICAL findings, gitleaks
reports 0 leaks after the narrow exact-match allowlist for illustrative curl
commands, and the Syft CycloneDX SBOM contains 2799 components.

Three GitHub Actions runs succeeded before this documentation upgrade:
[48745450122](https://github.com/mandalbikash52012-oss/CloudTaskOps/actions/runs/48745450122),
[48745924036](https://github.com/mandalbikash52012-oss/CloudTaskOps/actions/runs/48745924036) and
[48755275521](https://github.com/mandalbikash52012-oss/CloudTaskOps/actions/runs/48755275521).
They do not imply that any deployment happened.

**CI validates only — never deploys.**
