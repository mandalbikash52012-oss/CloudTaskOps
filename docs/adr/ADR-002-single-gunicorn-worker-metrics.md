# ADR-002: One Gunicorn worker so in-process metrics stay consistent

- **Status:** Accepted and implemented.
- **Date:** 2026-12-11 (status confirmed)
- **Related:** [Monitoring](../MONITORING.md), [Dockerfile](../../Dockerfile),
  [Verification report](../../FINAL_VERIFICATION_REPORT.md)

## Context

`app/metrics.py` creates Prometheus `Counter`, `Histogram` and `Gauge` objects
as module-level globals. `observe_request()` increments them in `after_request`,
and `GET /metrics` exposes them with `generate_latest()`.

`prometheus_client` keeps those values in the memory of the process that
recorded them. Gunicorn, however, can pre-fork several worker processes. If it
does, each worker has its own private copy of the counters. A scrape of
`/metrics` reaches whichever worker handles that scrape, so it sees only that
worker's numbers.

This was not only theoretical. With two Gunicorn workers, the in-process
Prometheus counters were split across processes and a scrape could return no
series at all, even though requests had been handled. That was a real bug found
and fixed during verification. The current image starts Gunicorn with
`--workers 1 --threads 4`.

The project also has no real user traffic: the metrics exist to practise
instrumentation and dashboarding, not to report production load.

## Decision

Run **one Gunicorn worker with four threads**, and keep the simple in-process
Prometheus metrics.

The container command in the `Dockerfile` is:

```text
gunicorn --bind 0.0.0.0:${PORT:-8000} --workers 1 --threads 4 \
  --timeout 60 --access-logfile - --error-logfile - wsgi:app
```

Four threads share one process and therefore one set of counters, so every
request the instance serves is visible in a single `/metrics` response. The
uptime gauge also reflects one process start time. No multiprocess environment
variable or merge endpoint is needed at this scale.

## Consequences

### Positive

- Counters, error counts and the latency histogram are consistent across
  scrapes because there is only one process holding them.
- `/metrics` is a plain Flask endpoint; there is no extra sidecar, shared file
  or scrape-merge logic to operate.
- Four threads still give useful concurrency for I/O-bound work such as SQLite
  queries, with one connection per request on Flask's `g`.
- The historical two-worker bug does not recur.

### Negative

- One process limits CPU parallelism; Python threads do not give true parallel
  CPU execution for CPU-bound code. This is an acceptable trade-off for a demo.
- Metrics are instance-local. They are not aggregated across replicas, and they
  reset when the process restarts. The uptime gauge intentionally shows that
  restart.
- A single worker means a process-level failure affects all requests until
  Gunicorn restarts it. This is a demo, not a highly available deployment.
- If we later scale to multiple workers or replicas, the simple design stops
  working without extra work.

### Required change when scaling out

To use more than one worker, configure `PROMETHEUS_MULTIPROC_DIR` and a merge
endpoint so a scrape combines the counters from every worker, or switch to a
push-based collector. PromQL must then aggregate across instances without
double counting. This is described in [Monitoring](../MONITORING.md) and is
**future work**, not implemented here.

## Alternatives

1. **Two or more workers with plain in-process metrics.** Rejected: this was the
   bug. Each scrape would show only one worker's counters and could show no
   series at all.
2. **Multiple workers with `PROMETHEUS_MULTIPROC_DIR` and a merge endpoint.**
   The standard solution when real parallelism is needed. Rejected for now
   because it adds shared state, cleanup rules and a more complex scrape path
   that the demo does not need.
3. **Push-based collection, for example a Pushgateway.** Moves aggregation out
   of the application, but adds another component and a new failure mode.
4. **Measure only at the reverse proxy or ingress.** Useful for request and
   status counts, but it cannot produce application labels such as endpoint
   or the application's uptime gauge.
5. **Fewer threads or one thread.** Simpler, but would reduce concurrency for
   no correctness gain.

## Verification / status

- **Status:** accepted and implemented. The historical two-worker counter bug
  was fixed by switching to one worker with four threads; request counters then
  appeared on `/metrics` and in Prometheus when re-verified locally.
- Locally verified on 2026-12-11: 91 tests pass with 94.6% branch coverage.
  Metrics behaviour is covered by the test suite and the `/metrics` endpoint.
- No claim is made about fake metrics, real production traffic, or an amd64
  build tested locally. The monitoring stack is a learning tool. See the
  [verification report](../../FINAL_VERIFICATION_REPORT.md) for what was
  actually observed.
