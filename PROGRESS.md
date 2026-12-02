# LedgerSplit V2 — Phase 3/4 review checkpoint

Updated: 2026-12-02
Branch: `feature/ledgersplit-v2`
Implementation base: `ddf7743`
Status: **Phases 3 and 4 accepted for local development.** This does not constitute production approval; Phase 5 has not started.

## Completed implementation

- Centralized email normalization and applied it consistently to password login, account linking, registration, and password recovery.
- Added fixed-window, Redis-backed account and IP attempt controls for password login, Google account linking, and recovery. Attempts are reserved atomically before password verification; successful authentication does not erase concurrent attempt history.
- Reused the existing PostgreSQL password reset service; added generic forgot/reset APIs, SMTP delivery configuration, Mailpit for local development, and recovery pages integrated with the existing UI.
- Kept reset tokens out of request URLs by placing them in the URL fragment. The reset page removes the fragment from browser history after reading it; reset submissions send the token in the request body.
- Added best-effort preferences cache-aside behavior with TTL and Redis outage fallback. PostgreSQL remains authoritative. Generation-scoped atomic Redis reads/writes and row-locked database reloads prevent stale in-flight cache fills from overwriting or serving a newer generation.
- Kept PostgreSQL authoritative for financial records, permissions, and authentication sessions. No financial calculations, ledger operations, group authorization, or payment flows were changed.

## Final verification evidence

- **Backend:** `.venv\Scripts\python.exe -m pytest -q` with dynamically discovered Redis host port and `TEST_REDIS_URL` on logical DB 15: **795 passed, 0 skipped, 2 warnings**. PostgreSQL test DB was confirmed as `ledgersplit_test_db`, distinct from the development DB. Warnings are the existing `TestPayload` collection warning and Starlette's deprecated expense response constant.
- **Regression comparison:** the previously verified checkpoint was 777 passing tests; the current full suite has 795 passing tests. No existing tests were removed, weakened, or excluded for this work.
- **Frontend:** `npm run test`: **116 passed across 11 files**. `npm run lint` passed with four existing React warnings. `npm run build` passed, including `tsc -b` and Vite production build.
- **Database/containers:** `python -m alembic check` reported no new upgrade operations. Both base and load Compose configurations passed `config --quiet`.
- **Live Mailpit/browser flow:** registered a synthetic account, submitted the recovery form through the Compose frontend proxy, received the real SMTP message in Mailpit, opened its reset link in the browser, and completed the reset form. The delivered link used a fragment (no token query string), and the browser URL no longer contained the fragment after page load.
- **Live HTTP behavior:** reset `200`; old-password login `401`; new-password login `200`; pre-reset access-token request `401`; pre-reset refresh cookie `/auth/refresh` `401`; reset-token reuse `400`. The refresh test preserved and reused the pre-reset cookie, not a later login cookie.
- **Redis outage/recovery:** using a temporary local backend with rate limiting enabled and the local development database, stopping the Compose Redis service produced login `503`, preferences database fallback `200`, and logout `204`. Redis was restarted and login recovered to `200`. The temporary backend container was removed; Compose services and Redis health were verified afterward.
- **Multi-process concurrency:** eight independent Python processes shared an isolated DB-15 counter with limit five; exactly five were allowed and the stored count was five.
- **Redis persistence/expiration:** isolated synthetic Redis data survived a local Redis restart; a short-lived test key expired as configured. These checks used test-only keys and no database or volume was deleted.
- **Token observability:** backend/frontend proxy log scan found zero reset-token-shaped or reset-query matches after the live workflow. Reset tokens are excluded from the trace exporter attribute allowlist; only approved route/status/request metadata is exported. Reset tokens were not printed in test summaries.
- **Repository checks:** `git diff --check` passed, with only Windows LF/CRLF notices. `compose.load.yaml` is tracked and was confirmed to contain no credentials. `.env` and `.env.docker` were not inspected or modified. Existing frontend production API configuration remains `/api` in the Docker build.

## Decisions and documented limitations

- Account-level limits reduce distributed brute force but permit targeted temporary account lockout. Fixed-window limits can allow boundary bursts. Both are documented; thresholds remain configurable.
- Forgot-password responses are generic for known and unknown accounts. Delivery is deferred until after the response, and SMTP failure logging is generic. Database lookup timing can still differ slightly by account existence.
- A Redis failure does not disable login protection when rate limiting is enabled; authentication fails closed with `503`. Logout remains available. Preferences reads fall back to PostgreSQL.
- If Redis is unavailable during preference invalidation, an old cache entry may remain until its bounded TTL expires. Generation checks prevent concurrent stale fills after successful invalidation; PostgreSQL remains authoritative.
- SMTP delivery is configured for local Mailpit. No production SMTP provider or production service was changed.
- Production readiness remains unverified and is not included in this local-development acceptance. Before production use, separately review/approve: production Redis availability, authentication/TLS/network protections and capacity; a dedicated rate-limit HMAC secret and rotation; trustworthy proxy/IP configuration for each deployment; rate-limit enablement/thresholds; IPv6 and distributed abuse considerations; and malformed-request and refresh-session policy. No production settings or services were changed.
- Full regression has zero skips. Remaining warnings are noted above; no tests were removed, weakened, or excluded as part of this implementation.

## Phase 3/4 checkpoint files

The intended checkpoint contains only these implementation and verification files:

```
.env.example
app/api/auth.py
app/api/users.py
app/core/account_security.py
app/core/cache.py
app/core/config.py
app/schemas/user.py
app/services/authentication_services.py
app/services/email_service.py
app/services/google_auth_service.py
app/services/password_reset_service.py
app/services/user_service.py
compose.yaml
docs/PASSWORD_RECOVERY.md
frontend/src/App.tsx
frontend/src/pages/ForgotPasswordPage.tsx
frontend/src/pages/LoginPage.tsx
frontend/src/pages/PasswordRecoveryPages.test.tsx
frontend/src/pages/ResetPasswordPage.tsx
tests/test_account_normalization.py
tests/test_auth_rate_limit.py
tests/test_cache_resilience.py
tests/test_email_service.py
tests/test_password_recovery_api.py
tests/test_rate_limit_concurrency.py
PROGRESS.md
```

`frontend/Dockerfile` and `app/services/oauth_account_service.py` are tracked but unchanged from `ddf7743`; they are not part of this checkpoint. Also exclude `frontend/README.md`, `frontend/test-results/`, `performance/results/*.csv`, `.env`, `.env.docker`, `AGENTS.md`, `ROADMAP.md`, and unchanged `compose.load.yaml`. Do not merge, deploy, or begin Phase 5 as part of this checkpoint.
