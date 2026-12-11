# ADR-001: SQLite now, PostgreSQL as a documented future option

- **Status:** Accepted for the current project. SQLite is implemented;
  PostgreSQL is future work.
- **Date:** 2026-12-11 (status confirmed)
- **Owner:** CloudTaskOps project
- **Related:** [Architecture](../ARCHITECTURE.md), [Deployment](../DEPLOYMENT.md)

## Context

CloudTaskOps is a teaching project with a public read-only demo and a local
development setup. It must be possible to clone the repository and run the app
with `python run.py` or Docker without installing or configuring a database
server, creating credentials, or running migrations.

The application has two front doors, a server-rendered web UI and a JSON API,
but both call the same `TaskService`. Data lives in a single `tasks` table. The
public deployment runs with `DEMO_MODE=true`, so visitors can read but not
change the shared demo rows. There are no user accounts and no per-user data.

We want the SQL to be visible to a beginner, so the project deliberately uses
Python's standard-library `sqlite3` module instead of an ORM. The repository is
also the natural boundary for a later database change: routes and services do
not build SQL.

The question is whether to adopt PostgreSQL now or keep SQLite. There is **no
PostgreSQL implementation in this repository** — no driver, connection string,
migration tool or PostgreSQL service.

## Decision

Use a local SQLite database file (`instance/cloudtaskops.db` by default,
configurable with `DATABASE_PATH`) for this project.

Concretely:

- `app/db/database.py` owns the schema (`CREATE TABLE IF NOT EXISTS tasks` with
  `CHECK` constraints), three indexes, optional seeded demonstration rows, and
  connection lifecycle. `get_db()` creates a connection on Flask's `g` on first
  use; `close_db()` is registered with `teardown_appcontext`.
- `connect()` sets `foreign_keys = ON`, a 10-second timeout and a 5-second busy
  timeout. `row_factory = sqlite3.Row` gives dict-like rows.
- `app/models/task.py` defines the `Task` dataclass and `TaskRepository`. The
  repository is the **only** place that builds SQL. All user-controlled values
  are bound with `?` placeholders; update columns come from `EDITABLE_COLUMNS`
  and sort clauses from `SORT_CLAUSES`, so user input never becomes SQL text.
- `app/services/task_service.py` validates input and coordinates the repository;
  `TaskService(repository=...)` allows a test to inject a different repository.
- PostgreSQL is recorded as a **future option** for multi-user, multi-replica
  production, not as current behaviour.

## Consequences

### Positive

- Zero setup: the standard library supplies the driver and the database is a
  file. The app works offline and with no external service or secret.
- Tests are isolated: `tests/conftest.py` gives each test a temporary database
  through `create_app(overrides)`; no test touches real data.
- The SQL is short, readable and parameterised, which is exactly what a learner
  needs to see and audit.
- One connection per request is simple to reason about. With Gunicorn's four
  threads, each request still has its own `g.db`, so connections are not shared
  between threads.
- Startup is safe to repeat: the schema and seed steps use existence and count
  checks, so restarts do not duplicate demonstration rows.

### Negative

- A local file cannot be shared by multiple replicas. SQLite also has a single
  writer at a time; `busy_timeout` reduces lock errors but does not make the app
  horizontally scalable.
- There is no per-user isolation, no real authentication and no migration tool.
  The seeded rows are shared demonstration data.
- Durability and backups depend on the host filesystem, not on a managed
  database service.
- The SQL is SQLite-specific. A future move to PostgreSQL must translate the
  dialect in one layer instead of changing nothing.

## Alternatives

### PostgreSQL (chosen as a future option, not implemented)

PostgreSQL would provide a managed service, connection pooling, concurrent
writers, replication and a clear path to multi-user data. It is the right
answer for production but adds setup, credentials, a driver, schema migrations
and deployment work that this free demo deliberately avoids.

#### How a PostgreSQL migration would work through the repository interface

This is a plan, **not** work that has been done. No code change is claimed. The
existing seam is `TaskRepository`, whose public methods are `all()`, `get()`,
`create()`, `update()`, `delete()` and `stats()`. Routes and services call only
these methods and receive `Task` objects, so they would not need to change.

1. **Configuration first.** Add `DATABASE_URL` to `app/config.py` and rely on
   environment variables as today. Keep `DATABASE_PATH` as the local/demo
   default so the project stays zero-setup.
2. **Replace the connection provider, not the callers.** Change
   `get_db()` in `app/db/database.py` to return a pooled PostgreSQL connection
   or an ORM session stored on Flask's `g`. Keep `close_db()` as the teardown
   hook, now returning the connection to the pool instead of closing a file.
3. **Keep the repository interface stable.** Implement the same six methods in
   a PostgreSQL-backed repository. Because `TaskService` accepts an injected
   repository, a fake or in-memory repository can continue to serve unit tests
   without a real database.
4. **Translate SQL inside the repository only.** Expected changes: `?` placeholders
   become `%s`; `INTEGER PRIMARY KEY AUTOINCREMENT` becomes an identity column or
   sequence; `lastrowid` becomes a `RETURNING id` query; `sqlite3.Row` becomes a
   dict-like row that `Task.from_row()` can still read; `COLLATE NOCASE` is
   replaced with an equivalent expression or a case-insensitive index; and
   SQLite pragmas (`foreign_keys`, `busy_timeout`) are replaced by server-side
   foreign keys and pool settings. `CHECK` constraints and the Python-side date
   logic in `stats()` can stay.
5. **Add migrations.** Replace `CREATE TABLE IF NOT EXISTS` with a versioned
   migration tool such as Alembic, so schema changes are reviewable and
   reversible.
6. **Add real integration tests** against a disposable PostgreSQL instance and
   keep the existing fast unit tests that inject a repository. Re-run the same
   Ruff, pytest, coverage and CI gates.
7. **Update deployment and monitoring docs** only after the above is green. The
   public demo would still remain read-only under `DEMO_MODE=true`.

### ORM such as SQLAlchemy

An ORM would make database swapping easier, but it would hide the SQL that this
project exists to teach and would add more concepts for a beginner. Rejected
for now; it could be revisited with PostgreSQL.

### In-memory storage or a JSON file

Trivial to set up, but no real queries, constraints or transactions, and it
would not demonstrate SQL at all. Rejected.

### SQLite on a shared volume with several replicas

The file would be shared but the single-writer lock would remain, and failure
behaviour would be harder to reason about. Rejected.

## Verification / status

- **SQLite: implemented and verified.** On 2026-12-11, locally: 91 tests pass,
  94.6% branch coverage, Ruff clean. Tests use temporary databases via
  `tests/conftest.py`. Schema creation, seeding, parameterised queries,
  whitelisted updates and teardown are exercised by the test suite.
- **Public demo:** uses the same SQLite file with seeded demonstration rows and
  `DEMO_MODE=true`, so visitors cannot change the data.
- **PostgreSQL: not implemented, not benchmarked, not deployed.** No code change
  toward PostgreSQL is claimed in this ADR. The migration steps above are a
  documented future path.
- **Status:** accepted for the current single-replica project; revisit when
  multi-user data or more than one replica is actually required.
