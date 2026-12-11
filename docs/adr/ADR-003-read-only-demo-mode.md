# ADR-003: Read-only public demo mode as a compensating control

- **Status:** Accepted and implemented.
- **Date:** 2026-12-11 (status confirmed)
- **Related:** [Architecture](../ARCHITECTURE.md),
  [Security policy](../../SECURITY.md)

## Context

The public deployment at <https://cloudtaskops.onrender.com> is a free,
single-replica demonstration. It uses a shared SQLite file seeded with rows that
are explicitly labelled as demonstration data. There are no user accounts, no
per-user records and no login flow.

Anyone on the internet can reach the public URL. Without a guard, a visitor
could submit a web form or call the JSON API to edit or delete the shared demo
rows. The optional `X-API-Key` is a simple access control for `/api/*`, not a
user identity, and CSRF tokens only stop cross-site form forgery — neither one
says who a user is or whether they should be allowed to change data.

We need a simple, uniform way to keep the public demo useful for reading while
preventing changes, without adding credential management to a teaching project.
Local development must still allow full CRUD so the features can be learned and
tested.

## Decision

Add a `DEMO_MODE` setting and enforce it once, in `before_request` in
`app/middleware.py`:

- When `DEMO_MODE=true` and the method is `POST`, `PUT`, `PATCH` or `DELETE`,
  raise `ForbiddenError`. The central error handlers return HTTP 403 with the
  same clear message for both the web UI and the JSON API: the demo is
  read-only and changes should be tried locally.
- This check runs **before** the API-key and CSRF checks. A valid key or a valid
  CSRF token does not override demo mode.
- `GET` requests, including the dashboard, API reads, `/health`, `/ready` and
  `/metrics`, still work.
- `DEMO_MODE=false` locally keeps full create, edit, toggle and delete
  behaviour, so development and tests exercise the real CRUD paths.
- Templates receive a `read_only` flag from the application context processor
  so the public UI can present itself as read-only.

Read-only demo mode is a **compensating control**: it reduces risk for this
shared demo. It is **not authentication**, and it is not a production security
boundary.

## Consequences

### Positive

- One check in one place covers every state-changing route, web form or API
  call. There is no risk of forgetting a route.
- The 403 is consistent and explains how to use the full app locally.
- No secret is required for visitors to read the demo, and no per-user database
  design is needed for a public teaching site.
- The shared demo rows stay intact while the local app remains fully
  functional.

### Negative and limits

- There is no identity, no per-user data, no authorization decision and no audit
  trail of who did what. The optional API key is shared access control, not a
  login.
- Read-only mode does not protect against excessive reads, scraping or load;
  there is no rate limiting in this project.
- Someone with access to the host configuration could change `DEMO_MODE` and
  restart the app. The control protects the application's behaviour, not the
  infrastructure.
- Public data is still public. Demonstration rows should never be treated as
  private or production data.
- A production system would need real authentication, authorization, per-user
  records, rate limiting, audit logging, CSRF and secure session cookies. Those
  are **future work**, not implemented here.

## Alternatives

1. **Real authentication and per-user accounts.** The correct answer for
   production, but too much setup and too many concepts for a free demo. It is
   the documented next step, not the decision for today.
2. **A separate demo database that is reset after each change.** Visitors could
   still corrupt the demo until the reset, and it would add operational work.
3. **Block writes only in the API, leaving web forms writable.** Rejected: both
   front doors call the same service, and guarding only one would recreate the
   inconsistency this decision removes.
4. **Rate limiting or a web application firewall.** Useful complements, but
   they would not stop an ordinary user from submitting a valid form that
   deletes shared data.
5. **Run the demo without seed data.** An empty demo teaches less, and an empty
   table can still be filled with arbitrary content by visitors.

## Verification / status

- **Status:** accepted and implemented in `app/middleware.py` and
  `app/config.py`; the public deployment runs with `DEMO_MODE=true` and local
  development with `DEMO_MODE=false`.
- Tests use a `demo_app` fixture in `tests/conftest.py` to check that blocked
  methods return 403, while the standard fixtures keep CRUD enabled.
- Locally verified on 2026-12-11: 91 tests pass with 94.6% branch coverage.
- This ADR does not claim that the project has authentication, per-user
  isolation or production-grade access control. It documents a deliberate
  limitation of the public demo.
