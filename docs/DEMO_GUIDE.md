# CloudTaskOps v2 — five-minute demonstration guide

## Start (30 seconds)

```bash
cd ~/cloudtaskops
sh scripts/start-demo.sh
```

The script checks prerequisites, starts PostgreSQL/app/worker, waits for
readiness, applies safe migrations, creates a separate labelled showcase
workspace if absent, verifies health and opens `http://127.0.0.1:8001/`.

Sign in with the local-only credentials in `instance/demo-credentials.txt`
(if present). Existing credentials are never overwritten.

## Demonstration script

1. **0:00–0:30 — Overview.** Point to the metric cards: active projects,
   open tasks, incidents, healthy services, failed jobs, real app requests and
   measured latency. Switch the date filter to 30 days. Say: "Every number
   comes from the local PostgreSQL database or the in-process Prometheus
   registry; there are no simulated statistics."
2. **0:30–1:00 — Workspaces.** Show the workspace selector and the separate
   `Demo — Engineering Ops (sample data)` workspace. Explain that existing
   workspaces were not modified.
3. **1:00–1:45 — Projects & Tasks.** Open a project, show tasks, search and
   filter. Create a task, assign it, then move it on the Kanban board. Show the
   updated progress on the project and overview pages.
4. **1:45–2:30 — Incidents.** Open the sample incident, change status, add a
   comment and show the timeline. Explain severity and MTTR from real
   timestamps.
5. **2:30–3:15 — Services & Monitoring.** Show the monitored public health
   endpoint and its real check history (HTTP status and response time). Run a
   check live. Explain DNS validation, private-IP rejection, DNS pinning and
   no redirects.
6. **3:15–3:45 — Deployments.** Show webhook records and explain HMAC signature
   verification and duplicate-delivery protection.
7. **3:45–4:15 — Reports & Automation.** Show MTTR, availability and job
   status. Export the task CSV.
8. **4:15–4:45 — UI/UX.** Toggle dark mode, show the notification centre, user
   menu, mobile navigation and keyboard focus.
9. **4:45–5:00 — Security & operations.** Mention CSRF, RBAC, workspace
   isolation, rate limiting, single-worker constraint, backup/restore and
   local-only admin ports.

## Stop / restart / cleanup

```bash
sh scripts/stop-demo.sh        # stops containers, keeps database volume
sh scripts/start-demo.sh       # restart
docker compose -f docker-compose.platform.yml logs app --tail=50
docker compose -f docker-compose.platform.yml exec -T app python platform_cli.py process-jobs
```

To remove the demo volume entirely (destructive; only with explicit approval):
`docker compose -f docker-compose.platform.yml down -v`.
