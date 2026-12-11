# Optional local monitoring — Prometheus and Grafana

> **Status:** Implemented in the application and verified locally. Prometheus
> config and alert rules passed `promtool`; the Compose stack started, scraped
> the app, and the Grafana dashboard was auto-provisioned. Monitoring stays
> local — no cloud monitoring account or credential is used.

## Application metrics

Exposed at `GET /metrics` in Prometheus text format:

| Metric | Type | Meaning |
|--------|------|---------|
| `cloudtaskops_http_requests_total{method,endpoint,status}` | Counter | Total HTTP requests by method, Flask endpoint and status code. |
| `cloudtaskops_http_request_duration_seconds_bucket/sum/count` | Histogram | Request latency distribution. |
| `cloudtaskops_http_errors_total{method,endpoint,status}` | Counter | Responses with status ≥ 400. |
| `cloudtaskops_uptime_seconds` | Gauge | Seconds since the process started. |
| `python_gc_objects_collected_total`, `process_*` | Default | Provided by `prometheus_client`. |

Structured JSON logs are written to stdout, one object per request, with
`method`, `path`, `endpoint`, `status` and `duration_ms`.

## Start the stack

```bash
cd /Users/bikashmandal/cloudtaskops
docker compose up -d --build                       # application on :8000
docker compose -f monitoring/docker-compose.monitoring.yml up -d
```

Open:

- Application: <http://127.0.0.1:8000/>
- Application metrics: <http://127.0.0.1:8000/metrics>
- Prometheus: <http://127.0.0.1:9090/>
- Grafana: <http://127.0.0.1:3000/> (default demo login `admin` / `admin`)

Change the Grafana password in `monitoring/docker-compose.monitoring.yml`
before sharing the stack with anyone.

## Generate traffic and see data

```bash
for i in $(seq 1 20); do
  curl -s http://127.0.0.1:8000/ >/dev/null
  curl -s http://127.0.0.1:8000/api/tasks >/dev/null
  curl -s http://127.0.0.1:8000/api/nope >/dev/null   # creates a 404 for error rate
done
```

In Prometheus, try:

```promql
sum(rate(cloudtaskops_http_requests_total[5m]))
sum by (status) (rate(cloudtaskops_http_requests_total[5m]))
histogram_quantile(0.95, sum by (le) (rate(cloudtaskops_http_request_duration_seconds_bucket[5m])))
cloudtaskops_uptime_seconds
```

> `rate()` needs at least two samples inside its window. Wait 2–3 minutes after
> starting before expecting non-empty rate panels.

In Grafana, open **Dashboards → CloudTaskOps → CloudTaskOps - Application
Overview**. It is provisioned automatically from
`monitoring/grafana/dashboards/cloudtaskops-dashboard.json`. You can also import
that JSON manually into another Grafana instance — select the Prometheus data
source with UID `prometheus`.

## Verify the stack

```bash
curl -s http://127.0.0.1:9090/-/ready
curl -s http://127.0.0.1:9090/api/v1/targets | python3 -m json.tool
curl -s http://127.0.0.1:9090/api/v1/rules | python3 -m json.tool
curl -s http://127.0.0.1:9090/api/v1/alerts | python3 -m json.tool
curl -s -u admin:admin http://127.0.0.1:3000/api/health
curl -s -u admin:admin 'http://127.0.0.1:3000/api/search?query=CloudTaskOps'
```

## Validate configuration without running

```bash
docker run --rm --entrypoint promtool \
  -v "$PWD/monitoring:/etc/prometheus:ro" prom/prometheus:v3.5.0 \
  check config /etc/prometheus/prometheus.yml

docker run --rm --entrypoint promtool \
  -v "$PWD/monitoring:/etc/prometheus:ro" prom/prometheus:v3.5.0 \
  check rules /etc/prometheus/alert_rules.yml
```

## Sample alerts

`monitoring/alert_rules.yml` defines four rules:

- `CloudTaskOpsInstanceDown` — target `up == 0` for 1 minute (critical).
- `CloudTaskOpsHighErrorRate` — more than 5% errors for 2 minutes (warning).
- `CloudTaskOpsHighLatency` — p95 above 0.5 s for 2 minutes (warning).
- `CloudTaskOpsRecentlyRestarted` — uptime under 60 s (info).

They are for practice only: no Alertmanager or notification channel is
configured.

## Multi-worker caveat

`prometheus_client` stores counters in process memory. The image runs **one
Gunicorn worker with four threads** so a scrape sees all requests. If you scale
to multiple workers, configure `PROMETHEUS_MULTIPROC_DIR` and a merge endpoint,
or use a push-based collector. Otherwise each scrape sees only one worker's
numbers.

## Stop and clean up

```bash
docker compose -f monitoring/docker-compose.monitoring.yml down -v
docker compose down
```
