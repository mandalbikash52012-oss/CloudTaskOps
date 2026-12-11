# REST API documentation — CloudTaskOps v1

Base URL:

- Local Python: `http://127.0.0.1:5000`
- Docker Compose: `http://127.0.0.1:8000`
- Render: `https://<your-service>.onrender.com`

All request and response bodies are JSON (`application/json`) except
`/metrics`, which is Prometheus text. A machine-readable OpenAPI 3.0 document
is in [`openapi.yaml`](openapi.yaml).

## Response envelope

Success:

```json
{ "success": true, "data": {}, "message": "Optional human-readable message" }
```

Error:

```json
{
  "success": false,
  "error": {
    "code": "validation_error",
    "message": "Please correct the highlighted fields.",
    "details": { "title": "This field is required." }
  }
}
```

`details` appears only for validation errors.

## Endpoints

| Method | Path | Description | Success status |
|--------|------|-------------|----------------|
| GET | `/api/tasks` | List/search/filter/sort tasks | 200 |
| GET | `/api/tasks/{id}` | Get one task | 200 |
| POST | `/api/tasks` | Create a task | 201 |
| PUT | `/api/tasks/{id}` | Update supplied fields | 200 |
| DELETE | `/api/tasks/{id}` | Delete a task | 200 |
| GET | `/api/stats` | Dashboard statistics | 200 |
| GET | `/health` | Liveness + database check | 200 / 503 |
| GET | `/ready` | Readiness check | 200 / 503 |
| GET | `/metrics` | Prometheus metrics (text) | 200 |

## Task object

```json
{
  "id": 1,
  "title": "Review CI/CD pipeline",
  "description": "Demo data: check the lint, test and Docker build stages.",
  "completed": false,
  "priority": "high",
  "due_date": "2026-12-12",
  "created_at": "2026-12-11T06:00:00+00:00",
  "updated_at": "2026-12-11T06:00:00+00:00"
}
```

Field rules:

- `title`: required on create, 1–120 characters after trimming.
- `description`: optional string up to 1000 characters.
- `priority`: one of `low`, `medium`, `high` (default `medium`).
- `completed`: boolean. JSON booleans, `0/1` and common form strings accepted.
- `due_date`: `YYYY-MM-DD` or `null`. A real calendar date is required.
- `created_at` / `updated_at`: UTC ISO-8601 timestamps, managed by the server.

## Query parameters for `GET /api/tasks`

| Parameter | Allowed values | Default | Meaning |
|-----------|----------------|---------|---------|
| `q` | text ≤ 120 chars | `""` | Case-insensitive search in title and description. |
| `status` | `all`, `pending`, `completed` | `all` | Filter by completion state. |
| `priority` | `all`, `low`, `medium`, `high` | `all` | Filter by priority. |
| `sort` | `newest`, `oldest`, `priority`, `title`, `due` | `newest` | Sort order. |

## Example requests

### List all tasks

```bash
curl -s http://127.0.0.1:8000/api/tasks | python3 -m json.tool
```

### Search, filter and sort

```bash
curl -s "http://127.0.0.1:8000/api/tasks?q=grafana&status=pending&sort=priority" \
  | python3 -m json.tool
```

### Get one task

```bash
curl -s http://127.0.0.1:8000/api/tasks/1 | python3 -m json.tool
```

### Create a task

```bash
curl -i -X POST http://127.0.0.1:8000/api/tasks \
  -H 'Content-Type: application/json' \
  -d '{"title":"Prepare demo","description":"Explain the architecture","priority":"high","due_date":"2026-12-20"}'
```

Expected: `201 Created`, `Location: /api/tasks/<new-id>`.

### Update a task (partial update)

```bash
curl -i -X PUT http://127.0.0.1:8000/api/tasks/1 \
  -H 'Content-Type: application/json' \
  -d '{"completed":true,"description":"Finished after review"}'
```

Omitted fields keep their current values.

### Delete a task

```bash
curl -i -X DELETE http://127.0.0.1:8000/api/tasks/1
```

### Statistics

```bash
curl -s http://127.0.0.1:8000/api/stats | python3 -m json.tool
```

Example response:

```json
{
  "success": true,
  "data": {
    "total": 6, "completed": 2, "pending": 4,
    "high_priority_pending": 1, "overdue": 0, "due_soon": 3,
    "completion_rate": 33.3
  }
}
```

### Health, readiness and metrics

```bash
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/ready
curl -s http://127.0.0.1:8000/metrics | head -30
```

## Access control

If the `API_KEY` environment variable is set, every `/api/*` request must
include:

```bash
curl -H 'X-API-Key: YOUR_TOKEN' http://127.0.0.1:8000/api/tasks
```

A missing or wrong key returns `403 Forbidden` with `error.code = "forbidden"`.
`/health`, `/ready` and `/metrics` remain public for monitoring systems.

## Status codes

| Code | Meaning in this API |
|------|---------------------|
| 200 | Successful read/update/delete. |
| 201 | Task created; `Location` header points to it. |
| 400 | Validation error (see `error.details`). |
| 403 | Missing/invalid API key or CSRF token. |
| 404 | Task or path not found. |
| 405 | Method not allowed for this path. |
| 413 | Request body exceeds 1 MiB. |
| 415 | API request body is not `application/json`. |
| 500 | Unexpected server error (details logged server-side only). |
| 503 | Health/readiness check failed (database unavailable). |

## Notes

- API mutations require JSON; a plain HTML form POST to `/api/tasks` is rejected
  with 415. This also prevents simple cross-site form-based CSRF.
- All SQL is parameterised. Search text such as `' OR 1=1 --` is treated as
  literal text and simply matches nothing.
- Timestamps are UTC. Due dates are plain calendar dates without a timezone.
