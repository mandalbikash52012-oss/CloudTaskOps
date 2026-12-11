# Local monitoring — Prometheus and Grafana

> **Status:** Implemented in the app and validated locally. In this session
> `promtool` was installed and both `promtool check config` and
> `promtool check rules` succeeded. An **earlier session** started the Compose
> stack and observed both targets up, all four alert rules loaded and the
> dashboard provisioned; that run is recorded in
> [`FINAL_VERIFICATION_REPORT.md`](../FINAL_VERIFICATION_REPORT.md) and was **not**
> repeated in this session. No monitoring screenshots were captured in this
> session.

Monitoring stays local: no cloud monitoring account or credential is used.

## How the pieces fit together

```mermaid
flowchart LR
    A["CloudTaskOps app<br/>GET /metrics"] -->|"scrape every 15s"| P["Prometheus<br/>127.0.0.1:9090"]
    R["alert_rules.yml<br/>4 rules"] -.->|"evaluated every 15s"| P
    P -->|"data source uid: prometheus"| G["Grafana<br/>127.0.0.1:3000"]
    P -->|"pending / firing alerts"| X["No Alertmanager<br/>practice only"]
```

The application exposes metrics as plain text. Prometheus fetches them, stores
them locally and evaluates the alert rules. Grafana reads from Prometheus to draw
the dashboard. There is no Alertmanager, so alerts never send notifications.

## Application metrics

`GET /metrics` is defined in `app/health.py` and built in `app/metrics.py`.
Exposed metrics:

| Metric | Type | Meaning |
|--------|------|---------|
| `cloudtaskops_http_requests_total{method,endpoint,status}` | Counter | Total requests by method, Flask endpoint and status code. |
| `cloudtaskops_http_request_duration_seconds_bucket/sum/count` | Histogram | Request latency distribution, used for percentiles. |
| `cloudtaskops_http_errors_total{method,endpoint,status}` | Counter | Responses with status 400 or higher. |
| `cloudtaskops_uptime_seconds` | Gauge | Seconds since the application process started. |
| `python_gc_*`, `process_*` | Default | Provided automatically by `prometheus_client`. |

The label values are **bounded**: `endpoint` is the Flask route name (for example
`api.tasks`), not the raw URL. Raw URLs would include many unique values such as
task IDs, which would make the metrics grow without limit. The `/metrics` request
itself is excluded from the counters to avoid self-inflation.

Related endpoints: `/health` returns 200 when the process is alive and SQLite
answers `SELECT 1`, `/ready` returns 200 when the app can accept traffic, and
`/metrics` returns the Prometheus text format. Structured JSON logs are also
written to stdout with `method`, `path`, `endpoint`, `status` and `duration_ms`.

## Start the stack

```bash
git clone https://github.com/mandalbikash52012-oss/CloudTaskOps.git && cd CloudTaskOps
docker compose up -d --build                 # application on :8000

python3 -c "import secrets; print(secrets.token_urlsafe(24))"
cp monitoring/.env.example monitoring/.env
# Put the generated password in monitoring/.env as GRAFANA_ADMIN_PASSWORD.
docker compose -f monitoring/docker-compose.monitoring.yml up -d
```

Grafana **requires a generated password** from `monitoring/.env`; there is no
committed default. `monitoring/.env` is git-ignored. The Compose file fails with a
clear message if you forget the password. Both admin interfaces are bound to
loopback only: Prometheus on `127.0.0.1:9090` and Grafana on `127.0.0.1:3000`.

Open:

- Application: <http://127.0.0.1:8000/>
- Application metrics: <http://127.0.0.1:8000/metrics>
- Prometheus: <http://127.0.0.1:9090/>
- Grafana: <http://127.0.0.1:3000/> (log in with `admin` and the password you generated)

## Validate configuration without starting anything

```bash
promtool check config monitoring/prometheus.yml
promtool check rules monitoring/alert_rules.yml
```

Why this matters: it catches broken YAML and invalid PromQL in seconds, without
running containers. In this session the first command reported **SUCCESS: 1 rule
files found** and the second **SUCCESS: 4 rules found**.

Two real defects were found and fixed here:

1. `rule_files` used the container-absolute path
   `/etc/prometheus/alert_rules.yml`, which broke local `promtool` checks. It is
   now the relative `alert_rules.yml`. Prometheus resolves relative paths against
   its config file directory, so inside the container it still reads
   `/etc/prometheus/alert_rules.yml`.
2. The high-error-rate alert used `clamp_min(sum(rate(requests[5m])), 1)` as its
   denominator. That floor hid the real ratio during quiet periods. It is now
   `clamp_min(..., 0.001)`, which still avoids division by zero but keeps the
   errors-per-request fraction.

## Generate traffic and see data

```bash
for i in $(seq 1 20); do
  curl -s http://127.0.0.1:8000/ >/dev/null
  curl -s http://127.0.0.1:8000/api/tasks >/dev/null
  curl -s http://127.0.0.1:8000/api/nope >/dev/null    # creates a 404 for error rate
done
```

Useful queries in the Prometheus UI:

```promql
sum(rate(cloudtaskops_http_requests_total[5m]))
sum by (status) (rate(cloudtaskops_http_requests_total[5m]))
histogram_quantile(0.95, sum by (le) (rate(cloudtaskops_http_request_duration_seconds_bucket[5m])))
cloudtaskops_uptime_seconds
```

> `rate()` needs at least two samples inside its window, and Prometheus scrapes
> every 15 s. Wait 2–3 minutes after starting before expecting non-empty rate
> panels.

## Alert rules

`monitoring/alert_rules.yml` defines four rules:

| Alert | Condition | For | Severity |
|-------|-----------|-----|----------|
| `CloudTaskOpsInstanceDown` | `up{job="cloudtaskops"} == 0` | 1 m | critical |
| `CloudTaskOpsHighErrorRate` | errors / requests > 5% (over 5 m) | 2 m | warning |
| `CloudTaskOpsHighLatency` | p95 request duration > 0.5 s | 2 m | warning |
| `CloudTaskOpsRecentlyRestarted` | `cloudtaskops_uptime_seconds < 60` | 1 m | info |

These are practice rules only: no Alertmanager or notification channel is
configured. They are not an SLO report; see [Proposed demonstration SLOs](SLO.md)
for that distinction.

## Dashboard

Grafana auto-provisions the Prometheus data source (UID `prometheus`) from
`monitoring/grafana/provisioning/datasources/datasource.yml` and the dashboard
from `monitoring/grafana/dashboards/cloudtaskops-dashboard.json` through
`monitoring/grafana/provisioning/dashboards/dashboards.yml`. The dashboard title
is **CloudTaskOps - Application Overview**; open it under **Dashboards →
CloudTaskOps**. Its panels cover error rate, uptime, requests per second by
status, p95 latency and requests by endpoint. You can also import that JSON into
another Grafana instance and select the Prometheus data source.

To confirm the stack is healthy (these checks were done in the earlier recorded
run, not this one):

```bash
set -a; source monitoring/.env; set +a   # load the generated password into this shell
curl -s http://127.0.0.1:9090/-/ready
curl -s http://127.0.0.1:9090/api/v1/targets | python3 -m json.tool
curl -s http://127.0.0.1:9090/api/v1/rules | python3 -m json.tool
curl -s -u "$GRAFANA_ADMIN_USER:$GRAFANA_ADMIN_PASSWORD" http://127.0.0.1:3000/api/health
```

## Multi-worker caveat

`prometheus_client` counters live in process memory. The image runs **one Gunicorn
worker with four threads** so a single scrape sees all requests. If you scale to
multiple workers, configure `PROMETHEUS_MULTIPROC_DIR` and a merge endpoint, or
use a push-based collector; otherwise each scrape sees only one worker's numbers.
This issue was found and fixed in the earlier recorded session.

## Stop and clean up

```bash
docker compose -f monitoring/docker-compose.monitoring.yml down -v
docker compose down
```

`-v` removes the local Prometheus and Grafana volumes, so scraped history is
deleted.

## Related documentation

- [Local Kubernetes demo](KUBERNETES.md)
- [Optional Terraform demonstration](TERRAFORM.md)
- [Proposed demonstration SLOs](SLO.md)
