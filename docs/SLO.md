# Demonstration SLOs — PROPOSED targets only

> **PROPOSED — not measured, not a commitment.** These are learning targets for a
> local demo. There is **no historical measurement** and **no customer traffic**.
> Nothing here proves the app met these targets, and this is not a production SLO
> document.

An SLO (Service Level Objective) is a goal you agree to measure, such as "99% of
requests succeed". For a real service you would collect data for weeks, agree the
target with stakeholders, and track an error budget. Here we only write down what
we *would* measure so you can practise the queries.

## Proposed targets

| Objective | PROPOSED target | Measurement window |
|-----------|-----------------|--------------------|
| Availability | 99% during a local demo window | A 15-minute window while the demo is running. |
| Latency | p95 request duration < 500 ms | 5-minute rolling window. |
| Error rate | < 5% of requests return 4xx or 5xx | 5-minute rolling window. |

All three numbers are illustrative examples chosen for practice. They were not
derived from observed performance.

## How to measure them (Prometheus queries)

Run these in the Prometheus UI at <http://127.0.0.1:9090/> after starting the
stack described in [Local monitoring](MONITORING.md). The full metric list is in
`app/metrics.py`.

### Availability — proposed 99%

```promql
100 * avg_over_time(up{job="cloudtaskops"}[15m])
```

`up` is 1 when Prometheus scrape succeeds and 0 when it fails. `avg_over_time`
turns that into the fraction of time the target was up; multiplying by 100 gives a
percentage. A result of 100 means every scrape in the window succeeded. This is a
scrape-based proxy for availability, not a measurement from real users.

### Latency — proposed p95 < 500 ms

```promql
histogram_quantile(0.95, sum by (le) (rate(cloudtaskops_http_request_duration_seconds_bucket[5m])))
```

The result is seconds: compare it with `0.5`. `histogram_quantile` estimates the
95th percentile from the latency buckets; 500 ms is 0.5 s.

### Error rate — proposed < 5%

```promql
100 * sum(rate(cloudtaskops_http_errors_total[5m]))
    / clamp_min(sum(rate(cloudtaskops_http_requests_total[5m])), 0.001)
```

Compare the result with `5`. The `clamp_min(..., 0.001)` denominator, also used in
the corrected alert rule, avoids division by zero without hiding the ratio during
quiet periods.

### Why the queries need care

- `rate()` needs at least two samples inside its window. Scrapes happen every
  15 s, so wait 2–3 minutes after starting before trusting the numbers.
- A local demo produces only a handful of requests. One 404 can swing the error
  rate a long way, so the percentages are volatile and not representative.
- `cloudtaskops_uptime_seconds` resets when the process restarts; the counters do
  too, because `prometheus_client` keeps them in process memory.
- The app's `/api/stats` field `completion_rate` describes tasks, not reliability;
  it is not one of these SLOs.

## SLO vs alert rules

They are related but not the same thing:

| | SLO (this document) | Alert rules (`monitoring/alert_rules.yml`) |
|---|---|---|
| Purpose | A target we propose to measure and report on. | A live condition that fires an alert when something looks wrong. |
| Time scale | A defined demo window (15 m) or rolling 5 m window. | A condition must hold "for" 1–2 minutes before firing. |
| Output | A percentage or percentile you read. | Pending/firing alerts in Prometheus. |
| This session | No values were recorded. | Four rules passed `promtool check rules`. |

The alert thresholds (up == 0, error ratio above 5%, p95 above 0.5 s, uptime
under 60 s) resemble the proposed targets, but they are **operational signals**,
not proof that an SLO was met. There is no Alertmanager, so alerts send no
notifications.

## Why there is no historical data

This project is a local demonstration. No customer traffic has been sent to it,
no long-term baseline exists, and the earlier monitoring run was brief and is
only recorded as a verification exercise in
[`FINAL_VERIFICATION_REPORT.md`](../FINAL_VERIFICATION_REPORT.md). Do not present
these targets as measured results.

If this were a real service, the next steps would be to collect at least 30 days
of traffic data, agree targets with stakeholders, define an error budget, and
decide what action to take when the budget is exhausted. Those steps have **not**
been performed here.

## Related documentation

- [Local monitoring](MONITORING.md)
- [Local Kubernetes demo](KUBERNETES.md)
- [Optional Terraform demonstration](TERRAFORM.md)
