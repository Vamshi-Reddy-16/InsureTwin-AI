# Phase 6 security and authentication

Phase 6 adds first-party accounts while retaining the existing local JSON/SQLite
repositories. Passwords use Argon2id (`argon2-cffi`); sessions are revocable rows
whose browser token is stored only in an HttpOnly cookie as a SHA-256 digest. A
separate SameSite CSRF cookie is echoed through `X-CSRF-Token` for state changes.
Production deployments must set `APP_ENVIRONMENT=production`, a random
`AUTH_SECRET`, HTTPS, an explicit origin allow-list and a PostgreSQL `DATABASE_URL`.

The versioned migration at `app/core/migrations.py` creates users, sessions,
consents and resource ownership in the existing local database. Existing rows
without an ownership record remain read-only synthetic demonstration data; they
are never silently assigned to the first account. Authenticated claim and document
creates receive ownership records, and direct access by another account returns
403. Account deletion marks owned claims deleted and removes owned document files.

The current repository layer is deliberately kept stable for Phase 6. SQLite is
tested locally; PostgreSQL is a future migration target and is not claimed as
verified until an actual PostgreSQL integration run is available. Email
verification, password recovery, malware scanning and production monitoring are
not implemented. This remains a controlled prototype, not a compliance claim.
