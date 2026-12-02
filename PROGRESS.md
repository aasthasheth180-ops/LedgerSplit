# LedgerSplit V2 — Phase 5/6 implementation

Updated: 2026-12-02
Branch: `feature/ledgersplit-v2`
Implementation base: `56ee99663c132c35b708f36236f826c933f4763d`

Phases 1–4 are complete for local development. Phases 5 and 6 passed their separate local acceptance checks. The owner approved local-development acceptance subject to the final checkpoint verification recorded below. The owner approved per-group ordering, owner-scoped reporting and a historical baseline with explicit provenance. The roadmap now explicitly preserves the future receipt, payment evidence and banking assistance requirements.

## Phase 5 implementation checkpoint

- Added the Kafka Compose overlay, versioned financial event envelopes and transactional capture within existing financial service commits.
- Added ordered relay, expiring claims, durable inbox, reconciliation trigger, dead-letter records and replay tooling.
- Applied the additive migration to the verified test target. Alembic model check passed. The local Kafka container became healthy. The first real-broker order and redelivery test passed.
- The initial targeted run exposed a stale claim fence when claiming and acknowledging inside the same session. The claim now flushes before returning. The corrected targeted run passed eight tests with real Kafka.

- Phase 5 local checkpoint: 795 existing backend tests passed with real Redis DB 15, zero skipped and two existing warnings. Eight targeted delivery tests passed with real Kafka and no skips. Frontend: 116 passed.
- Linux worker image built and initialized topics twice. A synthetic record survived a real broker stop/start. The delivery collector emitted six metrics from the verified test database, and promtool passed firing/recovery checks for all three delivery rules. Base, load, monitoring and Kafka Compose config checks passed.
- The final combined regression will also collect the new tests together with the existing suite.

## Phase 6 implementation checkpoint

- Implemented PostgreSQL append-only audit and payment allocations, with historical cutover provenance and transactional capture in the existing mutation paths.
- Added periodic and event-triggered reconciliation, owner-scoped reports and finding transition history. Existing ledger services still own all financial writes and authorization.
- The first five audit tests passed. Coverage includes actor and correlation, historical provenance, allocation and audit rollback, append-only enforcement, finding lifecycle and owner scoping.
- Expanded integration coverage exercises both Kafka acknowledgement crash windows, broker dead-letter delivery, replay, report-writer concurrency, and legacy request fulfillment with explicit opening provenance.
- Local Compose applied both additive migrations. The API readiness and unauthorized audit endpoint behaved as expected. The live Prometheus financial scrape and eight metric series were verified. Promtool passed all five new alert firing and recovery cases using synthetic time series.
- A follow-up container check found a syntax error in the reconciliation CLI. Fixed the worker, added coverage for its event-triggered selection and verified application and migration compilation. Final worker and regression results are recorded below.

## Combined acceptance evidence

| Check | Result |
| --- | --- |
| Full backend regression | 811 passed, zero failed, zero skipped, two existing warnings, in 223.31 seconds. This final full run included the reconciliation CLI fix and used isolated PostgreSQL, real Redis DB 15 and real Kafka. |
| Final focused rerun after the worker fix | 16 passed, zero skipped in 23.69 seconds. It included real Kafka restart-window replay and dead-letter delivery and PostgreSQL report selection and snapshot concurrency. |
| Frontend regression | 116 passed, zero failed or skipped across 11 files. Frontend source was unchanged. |
| Local runtime | The backend passed readiness, unauthenticated audit access returned 401 and Prometheus scraped the financial metrics. The broker retained a synthetic message through stop/start. The final relay, consumer and reconciliation workers were all running with zero restarts. The scheduled reconciler persisted a recent report. |
| Infrastructure checks | Test and local development Alembic checks reported no new upgrade operations. All four Compose configurations passed. Promtool verified all five new alert firing and recovery scenarios using synthetic time series; live metric scraping was verified separately. |

Warnings were the existing TestPayload collection warning and the existing Starlette 422 deprecation. Phase 5 delivery is at least once and local Kafka has one broker. Replay relies on retained PostgreSQL outbox data. Phase 6 opening snapshots cannot establish historical actors or allocate historical payments. Group scans traverse retained audit history, and compensating transactions for unsupported corrections need a future authorized workflow. Production operation, external alerts and larger-scale retention remain unverified.

Phase 7 implementation has not begun.

## Verification commands

- Validated the configured test database and confirmed its server-side catalog name was ledgersplit_test_db.
- Ran `python -m alembic -c alembic_test.ini upgrade head` and `python -m alembic -c alembic_test.ini check` inside the workspace virtual environment. The local Compose backend also passed `alembic check`.
- Used `docker compose --env-file .env.docker port redis 6379` to resolve the Redis host port. Set TEST_REDIS_URL to the local binding with logical database 15 and set TEST_KAFKA_BOOTSTRAP_SERVERS to the loopback broker.
- Ran `python -m pytest -q -p no:cacheprovider` with PostgreSQL, Redis and Kafka configured. Targeted runs used the same pytest options with `tests/test_financial_events.py tests/test_financial_audit.py`.
- Ran `npm run test` in frontend for 116 passing tests across 11 files.
- Validated base, base plus load, base plus Kafka, and monitoring Compose configurations with `config --quiet`. Ran `promtool test rules` against `monitoring/prometheus/financial_alerts.test.yml`, and `promtool check config` against the live Prometheus config.
- Ran `git diff --check` and checked new files for trailing whitespace. The only notice was the pre-existing frontend README line-ending warning.

## Checkpoint file inventory

The checkpoint covers these 34 paths. Preserve the separate frontend README edit, handover agent instructions, frontend test results, performance CSVs and ignored local environment files.

```text
PROGRESS.md
ROADMAP.md
alembic/versions/6c0af87de101_financial_events.py
alembic/versions/6c0af87de102_financial_audit_and_reconciliation.py
app/api/financial_reports.py
app/core/correlation.py
app/core/financial_metrics.py
app/core/observability.py
app/financial_event_worker.py
app/financial_reconciliation_worker.py
app/main.py
app/models/__init__.py
app/models/financial_audit.py
app/models/financial_event.py
app/services/expense_service.py
app/services/financial_audit_service.py
app/services/financial_delivery_service.py
app/services/financial_event_service.py
app/services/financial_reconciliation_service.py
app/services/group_service.py
app/services/lifecycle_service.py
app/services/payment_request_service.py
app/services/payment_service.py
compose.kafka.yaml
compose.yaml
docs/FINANCIAL_EVENTS.md
docs/FINANCIAL_RECONCILIATION.md
monitoring/grafana/dashboards/ledgersplit-overview.json
monitoring/prometheus/financial_alerts.test.yml
monitoring/prometheus/prometheus.yml
monitoring/prometheus/rules/alerts.yml
requirements.txt
tests/test_financial_audit.py
tests/test_financial_events.py
```

## Historical Phase 3/4 review checkpoint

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
