# Remaining manual steps checklist

These steps require your own accounts, permission or a browser. They were
**not** performed during project creation, and no result is claimed here.

## A. Git and GitHub

- [ ] `cd /Users/bikashmandal/cloudtaskops && git init`
- [ ] Review `git status --short`; confirm no `.env`, `*.db`, `.tfstate` or
      `k8s/secret.yaml` files are staged.
- [ ] Create commits following `GIT_WORKFLOW.md` (only after verifying each
      phase).
- [ ] Create a GitHub repository named `cloudtaskops` (public or private).
- [ ] `git remote add origin <your-repo-url>` and `git push -u origin main`.
- [ ] Confirm no secret or personal data appears in the repository.
- [ ] Watch the GitHub Actions run on the push. Paste no badge until it is green.

## B. Render deployment (only when you authorise it)

- [ ] Sign up at <https://dashboard.render.com/register> using GitHub.
- [ ] Authorise Render access to the `cloudtaskops` repository.
- [ ] Create the service from `render.yaml` (New → Blueprint) or manually using
      `docs/DEPLOYMENT.md`.
- [ ] Generate and store a strong `SECRET_KEY` (Render can generate it).
- [ ] Decide whether to set `API_KEY`; remember it must be sent as `X-API-Key`.
- [ ] Confirm the compute plan is **Free** and no payment method is entered.
- [ ] Trigger the first deploy manually (`autoDeployTrigger: "off"`).
- [ ] Verify `<url>/`, `/health`, `/ready`, `/api/stats` and `/metrics`.
- [ ] Copy the verified live URL into `README.md` and `RESUME_PROJECT.md`.
- [ ] Note that the service sleeps after 15 idle minutes and SQLite data resets.

## C. Screenshots and presentation

- [x] Captured dashboard screenshots in light theme, dark theme and a 500 px
      narrow viewport (`docs/screenshots/`), and linked them from `README.md`.
- [ ] Optionally capture the create/edit dialog, delete confirmation,
      `/health`, `/metrics` and the Grafana dashboard for a fuller demo.
- [ ] Rehearse the 30-second, 2-minute and 5-minute scripts in
      `INTERVIEW_GUIDE.md` out loud.
- [ ] Re-run the 50-question self-test without looking at answers.

## D. Optional local demonstrations

- [ ] Start Minikube (`minikube start --driver=docker`), load the image and
      apply `k8s/` as described in `docs/KUBERNETES.md`.
- [ ] If you want to try Terraform, create an AWS key pair, set restricted
      CIDRs and run `plan` first. Do **not** run `apply` without a budget
      decision; run `destroy` afterwards.
- [ ] Run Trivy locally if you install it:
      `trivy image --severity HIGH,CRITICAL cloudtaskops:local`.

## E. Future improvements (not required for v1.0.0)

- [ ] Add PostgreSQL and a `DATABASE_URL` data layer.
- [ ] Add authentication and per-user tasks.
- [ ] Add rate limiting and audit logging.
- [ ] Enable multiprocess Prometheus metrics if you need multiple workers.

---

## What is already done for you

All source code, configuration, tests, documentation, manifests, pinned
dependencies and verification reports are in place. See
`FINAL_VERIFICATION_REPORT.md` for the exact results observed locally on
2026-12-11.
