# Remaining manual steps checklist

Most items are complete. Remaining items require your own approval, browser
action or a future decision, and no result is claimed until observed.

## A. Git and GitHub

- [x] Repository initialised and pushed to
      `https://github.com/mandalbikash52012-oss/CloudTaskOps`.
- [x] Commits created for the initial release, the CI fix and documentation
      updates; no secrets, databases or Terraform state were committed.
- [x] GitHub Actions runs verified as **success** (all jobs green), including
      `48745450122` and `48745924036`.
- [x] CI status badge added to `README.md`.

## B. Render deployment

- [x] Service created from `render.yaml` on the Free Docker plan.
- [x] Live URL verified: <https://cloudtaskops.onrender.com>.
- [x] `/`, `/health`, `/ready`, `/api/tasks`, `/api/stats` and `/metrics`
      verified with real HTTP requests.
- [x] Live URL added to `README.md`, `RESUME_PROJECT.md` and deployment docs.
- [x] Public service set to `DEMO_MODE=true` (read-only). After the final push,
      manually redeploy from the Render dashboard because
      `autoDeployTrigger: "off"`, then re-check the six endpoints above.
- [ ] Rehearse the live demo explanation from `INTERVIEW_GUIDE.md` section J.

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
- [x] Trivy scan executed locally via the official container image; zero
      HIGH/CRITICAL findings after the base-image patch.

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
