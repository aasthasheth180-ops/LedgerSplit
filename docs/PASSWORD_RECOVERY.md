# Password recovery and authentication cache

## Password recovery flow

1. `/auth/forgot-password` normalizes the submitted email and applies IP and account fixed-window limits.
2. The PostgreSQL reset service finds only active password-based accounts. Unknown, inactive and Google-only accounts return no token.
3. The API always returns the same high-level eligible-account message.
4. The generated 43-character token is hashed with SHA-256 before PostgreSQL storage and expires after 15 minutes.
5. Delivering a new token marks older outstanding tokens used.
6. `/auth/reset-password` applies the reset IP limit and atomically locks the user and reset token. It replaces the password and revokes active authentication sessions in the same database transaction.
7. A reset token cannot be reused.

SMTP is provider-neutral and uses `SMTP_HOST`, `SMTP_PORT`, optional credentials/TLS/SSL settings and `EMAIL_FROM_ADDRESS`. The Compose stack includes local Mailpit as a free local catcher. `PASSWORD_RESET_URL_BASE` controls the frontend reset link.

## Security boundaries

- Reset links carry tokens in the URL fragment (`#token=...`), which browsers do not send in HTTP requests or referrer headers. The reset page removes the fragment from browser history after reading it, then sends the token in the reset POST body. Raw tokens are not query parameters, Redis keys, analytics fields or application log fields. The tracing exporter uses an allowlist that excludes query strings and request bodies.
- Unknown and known eligible accounts receive generic API responses.
- The fixed-window Redis counters are atomic, but two attempts immediately across a boundary can consume two windows.
- Account counters can temporarily lock out a targeted account if an attacker or misconfigured client causes repeated failures. IP and account limits are therefore conservative and configurable.
- Redis is not authoritative for passwords, reset tokens or sessions.
- Successful authentication does not reset attempt counters.

## Cache behavior

User preferences use a Redis JSON cache with a configurable 300-second default TTL. PostgreSQL remains authoritative. Cache misses and Redis read/write/delete failures fall back safely to PostgreSQL or become best-effort invalidations. Authorization and financial reads do not use Redis cache-aside.

Preference cache entries are generation-scoped. Updates lock the PostgreSQL user row and advance the Redis generation before committing. Cache reads and fills use atomic compare-generation scripts; cache misses reload the locked PostgreSQL row. This prevents an in-flight stale database read from repopulating or returning an old cache generation after update invalidation. If Redis is unavailable during generation advance, an existing entry may be served until its bounded TTL expires; Redis outage reads bypass cache and use PostgreSQL.
