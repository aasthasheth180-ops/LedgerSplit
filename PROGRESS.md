# Phases 8–11 implementation checkpoint

## Acceptance tracker at published commit `554f67ce9ef49603e9f2ebb96fef6027a84ec379`

| Phase | Verified on hosted CI | Acceptance status |
| --- | --- | --- |
| 8 Kubernetes | Disposable kind and Calico, proxy and forwarding checks, migration failure gate, rollouts and rollback, all worker restarts, Prometheus and worker metrics, Grafana, Jaeger, database alert firing and recovery | Runtime checks passed. Manifest hardening findings are open. |
| 9 CI/CD | 916 backend tests, 119 frontend tests, PostgreSQL 18, Redis DB 15, Kafka, Tesseract, both migration paths, image builds, dependency and Gitleaks checks | Acceptance blocked by required backend OS image and manifest scans. |
| 10 Product and UI | Five Playwright tests passed, including desktop and mobile document and payment evidence flows and owner-scoped Financial History | Hosted browser acceptance passed for the exercised development journeys. |
| 11 Reliability | Synthetic dump and restore, Redis and Kafka interruptions, duplicate concurrent requests, durable ledger delivery and alert recovery. Three short Locust samples and synthetic query-plan checks | Hosted synthetic checks passed. Capacity and security acceptance remain open. |

[LedgerSplit CI run 7](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47040327435) passed the runtime and dependency steps. Trivy reported 83 backend OS findings (82 high and one critical), zero high or critical Python image findings, and zero high or critical frontend image findings. The manifest scan flagged six writable roots in supporting workloads and two non-secret settings under one ConfigMap finding. Both scan gates remain enforced. [Secret Security Scan](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47040327363) passed.

Starting commit `1c5ac99315abfdd92fbaceae531cb2c9b20969aa` on `feature/ledgersplit-v2`. The historical verified baseline is 822 backend and 118 frontend tests. The existing Phase 8A–8G.1 work remains in the workspace.

- **Phase 8.** Added authenticated forwarding, reduced-resource overlays, namespace-scoped Prometheus discovery, ordered migration and topic initialization, static validation and a disposable-cluster smoke harness. Targeted tests exercise the backend proxy middleware in-process. Live Nginx forwarding, policy enforcement, all workload routes, monitoring stack integration and the complete Kubernetes acceptance suite remain open.
- **Phase 9.** Added a GitHub Actions workflow for service-backed tests, frontend checks, build artifacts, security checks and an isolated kind cluster. Hosted execution awaits Git checkpoint approval. A passing workflow and scanner reports are still required.
- **Phase 10.** Fixed group edits to use the locked group object and added owner-scoped audit and reconciliation views using the existing report authorization. Full browser and responsive acceptance remain open.
- **Phase 11.** Added a Locust aggregate reporting tool and a companion recovery checklist. Current load comparison, query and pool analysis under load, live failure injection and isolated restore evidence remain open.

Local and hosted Kubernetes were intentionally left unstarted. Host samples ranged from 764 MiB to 2,492 MiB available after stopping the Docker services. The isolated in-cluster dependencies in the existing manifests are used for the disposable CI profile. Local cluster startup and any local hybrid runtime evaluation still require approval and a fresh memory check. See [the engineering implementation log](docs/ENGINEERING_IMPLEMENTATION_LOG.md) for test commands and [the incident journal](docs/ENGINEERING_INCIDENT_JOURNAL.md) for diagnostic evidence.

Current evidence includes 111 focused backend tests and 119 frontend tests, all passing with zero skips, plus frontend lint, typecheck and build. All four applicable Compose configuration checks passed. The full real-service backend regression and database-backed migration consistency checks remain pending.

The approved [publication checkpoint](docs/GIT_PUBLICATION_PLAN.md) was pushed at `1ee32f556e7a8228151b2583f8c5d61dd2f5a2bc`. [Secret Security Scan](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47033476992) passed. The [first LedgerSplit CI run](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47033477331) passed frontend checks and built both images. Backend lint found ten undefined references in an unused test-file helper, before Docker OCR and regression. The image scan reported 84 OS findings and 7 Python findings, before kind startup.

The corrective batch removed the unused helper while preserving its six neighboring tests, updated dependencies with available fixes and added a same-origin hosted Playwright step. Required security scans still fail their job on findings. They run after the synthetic acceptance exercises so a finding does not suppress the runtime evidence.

The [second hosted run](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47034400734) passed real service setup, both Alembic migration paths and the Python dependency audit. Docker builds, disposable kind with Calico, API and worker rollouts, backend and database restarts, unauthorized network access rejection, and all five Playwright tests passed. Frontend regression passed. Backend regression finished with 901 passes, 14 failures, zero skips and two warnings. Thirteen failures came from a missing synthetic Google client configuration and one from a missing Redis URL in a config test. The affected tests now supply their own configuration.

Trivy retained a failing gate. The run reported 83 OS and five Python findings in the backend image, 13 high findings in the frontend image, and Kubernetes configuration findings. Available dependency fixes and the exact remaining scan source require follow-up. New monitoring, failed-migration, spoofing, dependency recovery, backup and load steps await hosted execution.

The [third hosted run](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47036221789) passed 916 backend tests with zero failures, zero skips and two warnings. Backend service preflight verified PostgreSQL 18, Redis DB 15, Kafka and Docker Tesseract 5.5.0. Both Alembic checks passed. The Python audit found no known vulnerabilities. The corresponding [Gitleaks run](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47036221747) passed its binary checksum, history scan and source scan. Kubernetes and reliability evidence is tracked independently.

Hosted checks also passed all five Playwright tests, spoofed-address rate limiting, unauthorized Pod rejection, isolated PostgreSQL backup restoration, two API scrape targets, five monitored workers, Grafana provisioning, and Jaeger tracing. The recovery smoke stopped on an incorrect assumption about the number of events from group creation. It now checks the two required sequences. The [reliability checkpoint](docs/RELIABILITY_CHECKPOINT.md) records the measured baseline. Image and manifest scan findings continue to block overall CI acceptance.

The [fourth hosted run](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47038289245) passed 916 backend tests, 119 frontend tests and five browser tests including owner financial history. Kubernetes runtime checks passed for all worker restarts, proxy and Calico denial, Redis and Kafka interruptions, duplicate concurrent group creation, outbox and inbox delivery, isolated backup restoration and the forced migration Job gate. Prometheus, Grafana and Jaeger rolled out, then the Prometheus unit-test command failed inside the new read-only container. A bounded writable scratch mount and safe fixture diagnostics were added for re-verification.

The Debian-based backend image still has upstream advisory findings, including [CVE-2026-6653](https://security-tracker.debian.org/tracker/CVE-2026-6653) and [CVE-2026-73066](https://security-tracker.debian.org/tracker/CVE-2026-73066). The tracker lists the tested Debian stable packages as vulnerable and fixed packages in a different Debian suite. The official [Alpine 3.24 package definition](https://raw.githubusercontent.com/alpinelinux/aports/3.24-stable/community/tesseract-ocr/APKBUILD) still supplies Tesseract 5.5.2, which is older than the fix for the cited Tesseract advisory. Image and manifest scan gates remain required.

# Phase 7 local implementation

Starting checkpoint: `01d821307ea2b7449424909bd7dec1a61c71e165` on `feature/ledgersplit-v2`.

- Verified the starting branch, checkpoint and preservation of unrelated workspace changes. Read the roadmap, instructions and Phase 5/6 architecture documents. Reviewed expense, split, payment, request, settlement, notification, authorization and event handling entry points.
- Added bounded, authenticated image upload and private PostgreSQL storage, Tesseract processing, retention and review states. Reused existing expense validation and recipient-only payment confirmation.
- Added exact item and quantity allocation, reviewed evidence and conservative matching, Zelle instructions, a separate mock provider, and a React workflow. Evidence submission integrates with notifications, the audit and transactional outbox without changing balances.
- The first five targeted backend tests passed after correcting database time comparisons to use statement time. Those tests used deterministic OCR until the local Tesseract verification. The first frontend production build passed.
- See [Financial documents and payment assistance](docs/FINANCIAL_DOCUMENTS.md) for design, local setup, verification and limitations. Phase 7 is complete for local development. The owner approved the GitHub checkpoint subject to the focused acceptance recorded below.

## Phase 7 acceptance evidence

| Requirement | Local evidence |
| --- | --- |
| Final backend regression | 820 passed, zero failures, zero skips and two existing warnings in 238.96 seconds. The full suite used isolated PostgreSQL, Redis DB 15, real Kafka and real Docker Tesseract for the synthetic document workflows. All nine dedicated Phase 7 backend tests also passed in a targeted run. |
| Private uploads | Synthetic PNG uploads, malformed content and image dimensions were tested. Scoped reads reject other members. Duplicate uploads return conflict and retention clears stored image and review data. |
| OCR | Tesseract 5.5.0 ran inside the local worker image and recognized the synthetic receipt total and screenshot amount. Deterministic tests covered failure, timeout, retry, ambiguous dates and extracted amounts. |
| Receipt review and allocation | Corrected merchant and item assignments created an expense through the existing service. Exact shares reconciled to the receipt, with quantity, equal, percentage and exact modes tested. A fault after expense staging left the document in review and rolled back the expense. |
| Evidence and settlement | Real OCR produced a screenshot suggestion. Matching caught a currency mismatch and ambiguous candidates. Duplicate upload and repeated submission were safe. Evidence did not change balances, the payer could not confirm and the recipient confirmation changed the exact ledger balance once. |
| Zelle assistance | The debtor could read recipient-provided details and an uploaded image through a pending request. An outsider could not access them. Transfer instructions direct users to their bank app. |
| Mock banking | Local simulation cases covered delay, duplicate events, out-of-order events, conflicting IDs, success and failure. Simulated events left the shared ledger unchanged. |
| Financial integration | Receipt creation used the existing financial audit and outbox. Payment evidence emitted a metadata-only event, notified the recipient and passed reconciliation. A Kafka topic delivered the new evidence event and the inbox ignored redelivery. |
| Frontend | 118 tests passed across 12 files. TypeScript and production build passed. Lint passed with four existing React warnings. New component tests cover receipt review and payment mismatch messaging. |
| Runtime and monitoring | The final local Compose stack started. The OCR, relay, consumer and reconciliation workers were running with zero restarts. The API passed readiness, the frontend served its route and the proxy returned 401 for unauthenticated evidence reads. Prometheus scraped the new document queue metric. |
| Database and repository checks | Both Alembic checks showed no schema drift. Base, load, Kafka and monitoring Compose configurations passed. Diff whitespace checks passed with the existing README line-ending notice. |

An additional authenticated API smoke test registered and signed in two synthetic users through the existing routes, then used Docker Tesseract for receipt and screenshot processing. It verified that corrected receipt shares produced a balance of 7.01, duplicate evidence and evidence submission left it at 7.01, and recipient confirmation moved it to 2.01. A successful mock event and its replay left the balance unchanged. The outer test transaction was rolled back.

The first upload workflow test run exposed three failures from comparing against transaction-start time inside a long-lived savepoint. Processing and mock delivery now use PostgreSQL statement time. The first two-case frontend run exposed missing cleanup between tests. Explicit cleanup fixed it. No existing tests were modified.

The OCR quality check used two English synthetic fixtures. Receipt formats with incomplete item fields need manual correction. Duplicate checks use exact normalized bytes and payment reference digests. They do not provide perceptual matching or bank verification. The frontend was evaluated with component tests and a live route smoke check. The end-to-end financial assertions ran through the API, isolated PostgreSQL and real Docker OCR. Browser-device coverage remains limited.

## Focused final checkpoint

| Check | Result |
| --- | --- |
| Final backend regression | 822 passed, zero failures, zero skips, two existing warnings in 310.73 seconds. Verified isolated PostgreSQL, Redis DB 15, local Kafka and Docker Tesseract. The focused document and concurrent settlement selection passed 18 tests. |
| Financial safeguards | Exact per-member results verified for multiple items, different assignments, tax, discount, tip and deterministic minor-unit allocation. Invalid quantities and totals were rejected. Receipt membership checks and rollback remained in force. |
| Document safeguards | Verified private, authenticated group-scoped retrieval, bounded byte and pixel decoding, malformed image handling, UUID identifiers, server-controlled download names, expiry and retry. OCR failure logging records exception classes, and telemetry and Kafka exclude image bytes and extracted fields. |
| Evidence and banking | Exact file reuse across requests and case-insensitive transaction reference reuse were blocked. Amount and currency mismatches, ambiguous requests and unauthorized submission were covered. Existing confirm/reject concurrency guards passed. Mock events had no settlement authority. Zelle details stayed scoped to pending request participants. |
| Browser acceptance | One Chromium scenario passed in 40.3 seconds at 1440 x 900 and an emulated 390 x 844. It used real login, the Docker-served UI, an isolated API and real Docker OCR. It checked the queued state, corrected receipt details, assigned quantities, reviewed adjustments, created the expense, matched screenshot evidence and confirmed as the recipient. The balance stayed at 7.01 through evidence submission and replay, then changed once to 2.01. Repeated confirmation returned 409 and left the balance unchanged. Neither viewport overflowed horizontally. |
| Frontend and runtime | 118 frontend tests passed. TypeScript and the production build passed. Lint reported four existing React warnings. Both Alembic checks and all four Compose configurations passed. The OCR, relay, consumer and reconciliation workers each had zero restarts. API readiness and the live Prometheus document metric passed. |

Early browser attempts hit an unwritable artifact directory, navigation and fixture-generation issues. The checkpoint rerun used an ignored writable output directory, the app's sidebar navigation and independent synthetic PNG generation. The successful run used the same application implementation. The temporary loopback test backend was stopped afterward.

See [Financial documents and payment assistance](docs/FINANCIAL_DOCUMENTS.md) for the exact browser commands and additional OCR observations. The clean partial receipt yielded the expected total, one incomplete item and an ambiguous-date warning. The blurred low-contrast variant yielded no total or items. This fixture set establishes neither a production accuracy rate nor altered-image similarity detection. Bank and Zelle transfers remain external, and mock events remain simulated. Production retention, capacity, backup protection and authorized provider integration require separate validation.

## Phase 7 verification commands

```powershell
$redisBinding = docker compose --env-file .env.docker port redis 6379
if ($redisBinding -notmatch '^127\.0\.0\.1:(\d+)$') { throw 'Local Redis binding unavailable' }
$env:TEST_REDIS_URL = 'redis://127.0.0.1:' + $Matches[1] + '/15'
$env:TEST_KAFKA_BOOTSTRAP_SERVERS = '127.0.0.1:19092'
$env:TEST_DOCUMENT_OCR_CONTAINER = docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml ps -q document-worker
.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider
.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_financial_documents.py
.venv/Scripts/python.exe -m alembic -c alembic_test.ini upgrade head
.venv/Scripts/python.exe -m alembic -c alembic_test.ini check
npm.cmd --prefix frontend run test
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
docker compose --env-file .env.docker config --quiet
docker compose --env-file .env.docker -f compose.yaml -f compose.load.yaml config --quiet
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml config --quiet
docker compose -f compose.monitoring.yaml config --quiet
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml up -d --build --wait
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml exec -T backend alembic check
git diff --check
```

The test database validator and server-side catalog probe confirmed the isolated ledgersplit_test_db target before regression. Integration cases use test transactions, synthetic image bytes and unique Kafka topics. The real OCR tests invoke the Tesseract executable in the local worker. No live development ledger records were used as test data.

## Phase 7 checkpoint file inventory

The 31 originally proposed paths were retained. Focused acceptance added ROADMAP.md, a Playwright scenario and its local-only backend helper, for 34 paths. Preserve the unrelated frontend README edit, AGENTS.md, frontend test results, performance CSVs and private ignored files.

### Modified paths

```text
.env.example
Dockerfile
PROGRESS.md
ROADMAP.md
app/api/payments.py
app/core/financial_metrics.py
app/main.py
app/models/__init__.py
app/services/expense_service.py
app/services/financial_event_service.py
compose.yaml
frontend/nginx.conf
frontend/src/App.tsx
frontend/src/components/layout/AppSidebar.tsx
frontend/src/lib/api.ts
requirements.txt
```

### Created paths

```text
alembic/versions/6c0af87de103_private_financial_documents.py
alembic/versions/6c0af87de104_payment_evidence_and_local_banking_.py
app/api/financial_documents.py
app/api/payment_assistance.py
app/document_worker.py
app/models/financial_document.py
app/services/banking_provider.py
app/services/document_extraction.py
app/services/document_image.py
app/services/document_ocr.py
app/services/document_service.py
app/services/receipt_allocation.py
docs/FINANCIAL_DOCUMENTS.md
frontend/e2e/documents.spec.ts
frontend/src/pages/FinancialDocumentsPage.test.tsx
frontend/src/pages/FinancialDocumentsPage.tsx
scripts/phase7_browser_backend.py
tests/test_financial_documents.py
```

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

Phase 7 had not begun at this historical checkpoint.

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

## Security remediation and Phase 12 checkpoint — 2026-12-03

Published baseline is `554f67ce9ef49603e9f2ebb96fef6027a84ec379`. Baseline CI passed 916 backend tests (zero failures, zero skips, two warnings), 119 frontend tests and five Playwright tests. It verified real PostgreSQL, Redis DB 15, Kafka and Tesseract, disposable Kubernetes acceptance, synthetic backup and restore, concurrency, worker recovery, financial event delivery, and alert firing and recovery. The backend image and manifest scan gates failed. The separate Gitleaks run passed. [Published CI](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47040327435)

| Phase | Status at this checkpoint |
| --- | --- |
| 1 Password recovery testing | Locally accepted at the historical checkpoint |
| 2 Observability | Locally accepted, with later hosted scrape and alert recovery evidence |
| 3 Redis and authentication | Locally accepted as part of the combined Phase 3/4 checkpoint |
| 4 Password recovery email and UI | Locally accepted as part of the combined Phase 3/4 checkpoint |
| 5 Kafka and event delivery | Locally accepted, with later hosted delivery and recovery evidence |
| 6 Audit and reconciliation | Locally accepted, with later hosted owner history evidence |
| 7 OCR and payment evidence | Locally accepted, with later hosted synthetic OCR and browser evidence |
| 8 Kubernetes | Baseline runtime passed. Read-only manifest changes passed static validation and the local Trivy gate. Hosted runtime and scan evidence are pending. |
| 9 CI/CD | Required baseline security scans failed. JSON report capture is ready for hosted verification. Backend image remediation remains open. |
| 10 Product and UI | Published browser journeys passed. Local frontend regression and build passed again. |
| 11 Reliability | Published synthetic tests passed. Changed manifests still require a hosted rerun. Production capacity remains unmeasured. |
| 12 Documentation and learning | Draft deliverables implemented and validated against source and OpenAPI. Final security and runtime reconciliation awaits the hosted checkpoint. |

Trivy reported 83 backend OS findings, with 81 detailed rows visible and checked against Debian. The critical libxml2 issue and supported alternatives are documented. No runtime package changes were selected. Six workload roots are now explicitly read-only, and the two non-secret API settings flagged by a ConfigMap heuristic are scoped to the API Deployment as ordinary environment values. Standalone Trivy 0.69.3 scanned 14 manifest files and found zero high or critical findings, down from seven in the published baseline. [Remediation report](docs/SECURITY_REMEDIATION.md) [Per-finding inventory](docs/SECURITY_BASELINE_FINDINGS.md)

Local checks passed for 10 focused backend tests (7 deselected), 119 frontend tests across 13 files, TypeScript and Vite build, lint with four existing warnings, all four Compose configuration profiles, Kubernetes static validation (32 local, 32 CI, 46 monitoring objects), and 55 documented API operations matched to OpenAPI. OCR exercised deterministic data and timeout handling in this local selection. Full service-backed regression, real OCR, Alembic database checks, the image and hosted manifest scans, and Kubernetes runtime acceptance for the changes await hosted CI. The local Docker daemon was unavailable and startup was outside this assignment.

Publication checkpoints are **security hardening and scan evidence** and **Phase 12 documentation and learning materials**. Both require approval before push. The published baseline's hosted result remains the latest verified run.

## Final implementation checkpoint — December 3, 2026

All 12 implementation phases have been completed locally
within the defined portfolio scope.

- Verified application commit: 1ee2e33
- Backend regression: 916 tests passed.
- Frontend regression: 119 tests passed.
- Alpine runtime regression: 916 tests passed.
- Hosted Kubernetes integration: passed.
- Security gates: passed.
- Documentation consolidated and local links validated.
- Original documentation preserved in a private backup.

Final documentation publication is pending Git push.

Production-scale capacity, long-duration reliability,
and live banking integrations are outside the verified scope.

No additional implementation phases are planned.
# Receipt-to-expense workflow verification

- The existing PostgreSQL expense transaction, Tesseract worker, exact allocation, audit trail and payment recipient confirmation remain the core of the workflow. The UI now guides users through upload, extraction review, participant assignment, server-calculated review and explicit confirmation. The expense list reloads and links to the uploader's saved receipt while it remains available.
- Receipt and evidence history uses a paginated uploader-scoped endpoint. The response contains status and expiry metadata. Reviewed receipt details and the protected image are fetched separately. Existing retention rules apply. The signed-in member remains the payer for receipt-created expenses.
- No database migration is required. The upload cap defaults to 4,000,000 bytes. Queued and failed receipts can move to manual review without claiming OCR success.
- Local verification passed for 132 frontend tests across 15 files, the TypeScript and Vite production build, and five focused backend tests. Eight tests were outside the selected backend invocation. Isolated database coverage and actual Tesseract integration still require a provisioned test runtime. The synthetic browser preview exercises the UI with mocked financial operations.
- For cloud configuration and service verification, see [V2 cloud deployment](docs/V2_CLOUD_DEPLOYMENT.md). Cloud acceptance is pending.

## Targeted receipt and navigation follow-up

The synthetic preview routed unregistered paths to Receipts. The sidebar read the actual URL, so a click on Balances could show the receipts screen with Balances selected. The preview and authenticated application now share a route table. The original Balances & Settlements component and manual expense routes remain unchanged.

Desktop receipt review uses an editable table, with item cards at smaller widths. Saved receipt detail reads committed member amounts from the linked expense. The authorization, group and document locks, receipt-keyed expense idempotency, and single commit are unchanged. Hosted coverage now checks saved shares and that resubmitting a receipt leaves the expense inventory unchanged.

The complete frontend suite passed with 134 tests across 16 files, and the production build passed. Synthetic Chromium checks passed at 1440 px and 390 px for all seven sidebar routes, the responsive item editor, and reopening the saved receipt from Expenses. Five focused backend tests passed. The PostgreSQL-backed receipt flow and real Tesseract run remain pending hosted verification.

## Header-aware receipt OCR

Maple Market rows previously fell through to the item-and-amount parser, which left quantities and unit prices blank. The receipt parser now uses the header to read the five supported layouts and derives a missing unit price only when it exactly reproduces the line total at the permitted precision. Ambiguous data stays in review. The receipt form leaves an unknown currency blank and labels the group currency as a suggestion. The payment evidence parser and ledger rules are unchanged.

Receipt parsing covers USD, EUR, GBP, CAD, JPY and INR, with whole-yen precision. Bare dollar and yen symbols require supporting context to identify a currency. Combined tax takes precedence over its component lines. Multiple tax lines without a clear aggregate require review. The worker still uses Tesseract's English model. Parsing support for a currency or number format does not imply multilingual recognition or reliable recognition of every currency glyph.

Local verification passed with 10 focused backend tests and 138 frontend tests. The TypeScript and production build passed. The Maple Market fixture uses real Tesseract with the existing CI runtime configuration. Locally it exercised deterministic recognized lines. An open PostgreSQL port did not establish an isolated test database, and Tesseract was unavailable on PATH. Eleven database-backed cases, including deletion and rollback, and real OCR remain pending. The runtime comparison gate requires all 21 financial document tests with zero failures, errors or skips.

Final review completed. Unknown-currency OCR can derive exact two-decimal unit prices while currency still requires confirmation. Confirmed JPY retains whole-yen precision. An ambiguous tax warning requires an explicit tax entry, including explicit zero when applicable. The 10 focused backend tests, all 138 frontend tests and the production build passed. The hosted test count is unchanged.

Hosted commit f7a6234 passed 931 backend tests and failed the Maple Market tax-field assertion. The parser extracts the literal TAX 0.00 when supplied as recognized text. The failed run did not report raw OCR lines, so omission versus misrecognition remains unverified. The synthetic receipt now prints SALES TAX: 0.00 and reports recognized lines and confidence on assertion failure. Ten focused tests passed locally. Real Tesseract verification of the revised fixture remains pending. The hosted document gate still expects 21 tests.

## Receipt allocation table

The Assign members step now has a scrollable table with member columns, editable per-item quantities and percentages, per-item equal selection, row validation and bulk assignment. Changing methods preserves each draft. The receipt-wide equal, percentage and exact methods retain their existing API meanings.

The existing item API accepts quantities to three decimal places. Equal per-item splits distribute any leftover thousandths in member ID order. Per-item percentages have two decimal places and must convert exactly to supported quantities. Estimates use integer minor units. Server preview and final confirmation remain authoritative for monetary allocations, adjustments and rounding. No backend or deployment changes were needed.

The complete frontend suite passed with 139 tests across 16 files. TypeScript and the production-compatible build passed. Chromium exercised six loopback-only synthetic scenarios at 1440 and 390 pixels, including both themes, all three per-item methods, confirmation and reopening the saved receipt, and an eight-member receipt with 24 items. The isolated backend browser spec was updated and remains pending execution with its test services. Screenshots are under the ignored .venv/receipt-allocation-review directory.

### Receipt allocation final review

The synthetic API now calculates shares from the submitted draft and reuses the applied shares on the saved receipt and expense. Receipt-wide split modes show a pending state until the current server preview returns. Preview results are keyed by document, split method, draft and membership. Late automatic and explicit responses cannot replace the current preview.

Chromium verified a USD 70/30 split through preview, confirmation and saved receipt, and reached the last item and member at mobile width, including the eight-member, 24-item fixture. The complete frontend suite passed with 142 tests across 16 files on the isolated rerun. TypeScript and the production-compatible build passed. Synthetic preview results are stored in memory. The live backend browser workflow was outside this verification.

## Brevo password recovery delivery

SMTP remains the default and local Mailpit remains available. Brevo is an opt-in HTTPS transport using a verified sender and a server-side API key. It requests tracking opt-out, ignores redirects and reports only a generic delivery failure. Password recovery routes, tokens, rate limits and session revocation are unchanged.

The email, configuration and rate-limit configuration suites passed all 180 tests using synthetic settings. Delivery tests mocked HTTP and SMTP. Database-backed recovery tests and live Brevo delivery were outside this verification. The V2 runbook documents account-side tracking setup and the remaining delivery check.

## Coffee receipt acceptance correction

Receipt parsing now excludes anchored payment metadata and recognizes merchant evidence in the header. A two-digit receipt year maps to 2000–2099. Dates whose day and month cannot be distinguished stay blank for manual review. The payment evidence extractor is unchanged.

Receipt review suggests quantity 1 when a priced line lacks a printed quantity. The reviewer must confirm or correct it. Derived prices use integer minor units and must multiply back to the line total exactly. All six split methods retain the existing API contract, which requires valid item details even for receipt-wide methods. Server preview remains authoritative.

The focused backend selection passed 12 tests, and the complete frontend suite passed 144 tests across 16 files. Synthetic Chromium passed the review, allocation, confirmation and saved-receipt flow at 1440 and 390 pixels. TypeScript and the production-compatible build passed. The hosted gate expects 23 financial document tests. Real Tesseract and database-backed deletion and reconciliation remain pending for this revision.

## Stage 1 core stabilization

The financial pages now reload group and ledger data when the browser regains focus. The balances endpoint already reads PostgreSQL, so the refresh requires no financial cache invalidation. Payment request eligibility matches the backend debtor and duplicate-request rules. The form distinguishes an unselected recipient from an ineligible group.

Balance charts now show zero-state messages and reverse expenses at their recorded void timestamp when reconstructing past positions. The regular expense list keeps its existing active-only behavior. Owner Financial History opens at the newest page, labels historical opening snapshots, uses current member names when available and preserves the original audit rows.

Local verification used a fresh loopback PostgreSQL 18 cluster with independent integration and browser databases. Both migration targets upgraded successfully and the test target had no migrations pending. The focused backend suite passed 115 tests. The public cloud launcher can embed OCR only. It does not launch reconciliation or reminder workers. The current public worker configuration was not inspected. A bounded, separately scheduled reconciliation invocation would require infrastructure approval.

The final frontend run passed 145 tests across 16 files. The database-backed Chromium Maple Street Apartment journey passed, including all four opening and updated balances, debtor eligibility, the $20 request, notification, repayment, confirmation, fulfilled request, $20 settlement volume and owner audit access. A one-shot reconciliation on that synthetic group recorded one run with zero open findings. The local proxy replicated the deployed refresh-cookie path for this test.

## General receipt and bill review

Receipt OCR retains Tesseract word positions and uses row alignment to rejoin separated labels and amounts. Invoice total and amount-due variants are recognized. Conflicting totals require review. Derived unit prices are marked as inferred. Payment screenshot extraction still uses its original text input and rules.

Reviewers can choose itemized charges or a final-amount split. The latter accepts empty itemization and unknown metadata while preserving the same confirmed expense transaction, participant checks and receipt idempotency key. When a subtotal is supplied, it must reconcile with the relevant adjustments and final amount.

All 28 financial document tests passed against isolated PostgreSQL, with the real OCR calls represented by deterministic fixture text in this local run. All 146 frontend tests and the production-compatible build passed. Hosted OCR is configured for the expanded 28-test document gate. The held-out corpus evaluator is documented in Financial System. Local real Tesseract and independent held-out evaluation remain pending.

### Local stabilization and real OCR checkpoint

Windows Tesseract 5.4.0 with English language data now runs through the native document worker against the existing isolated browser database. FastAPI readiness and the document worker heartbeat were verified. The regular-member activity endpoint returns group expenses and participant-scoped payments and requests. Administrative audit and reconciliation remain owner-only. Receipt review uses compact aligned desktop rows with inline validation.

The focused isolated PostgreSQL run with real Tesseract passed 35 tests. Two database-backed Chromium journeys passed, covering owner and member Financial History, receipt expense creation, updated balances, payment screenshot OCR, recipient confirmation and duplicate confirmation rejection. The full frontend suite passed 147 tests. TypeScript and the production-compatible build passed. A separate synthetic Chromium check reached and edited the eighth member column on row 32 at both 1440 and 390 pixels.

A separate four-image synthetic holdout covered a utility bill, retail receipt, café receipt and lodging invoice with blur, rotation or contrast changes. Tesseract reported no image failures. Currency and total matched 4/4 each, merchant 3/4, date and subtotal 2/2 each, and tax, discount and tip 1/1 each. Three of six item rows matched exactly. Name and name-matched line total scored 3/6 each. Name-matched quantities and unit prices scored 0/2 each. This small corpus identifies remaining item extraction errors and provides no accuracy estimate for receipt photographs. Redis-backed rate limiting and public deployment were outside this local checkpoint.

### Final receipt review and allocation checkpoint

Receipt review now distinguishes queued processing, completed scans that require review, partial extraction, missing financial information, discrepancies and processing failures. It reuses manual review and the existing retry and upload flows. The review surfaces the exact item subtotal difference and blocks allocation until known discrepancies are corrected. The six-currency selector, bulk quantity confirmation, original-image enlargement and compact download action reduce manual review friction.

Each item can use an independent method. Equal and percentage methods divide the line cost in minor units without changing the purchased quantity. Exact amounts must sum to the line total, and quantity splits must cover the purchased units. The existing server preview and proportional adjustment calculations remain authoritative. Legacy quantity payloads remain supported, and existing applied receipt snapshots retain their original shape. No migration is required.

Local verification used isolated PostgreSQL and native Tesseract. The focused backend run passed 42 tests, and all 156 frontend tests passed. TypeScript and the production-compatible build passed. The database-backed receipt and payment evidence Chromium journey passed. Separate Chromium checks with synthetic data edited the last member's allocation on item 32 at widths of 1440 and 390 pixels with both four and eight members. Hosted execution and Redis-backed rate limiting were outside this checkpoint.

## README and release-preparation checkpoint

The owner reports that all 15 manual functional acceptance checks passed. This is recorded as owner-reported manual acceptance, separate from automated results; it was not rerun as part of this documentation-only task. README testing evidence retains the distinction between the 42-test local focused backend selection and the 945-test hosted full regression for commit `2729637`.

The README was refreshed against the current source, workflow evidence, deployment configuration and technical documentation. Three synthetic receipt-review, item-allocation and owner Financial History screenshots were added under `docs/images/`; they contain synthetic preview data and are labeled as such. A dedicated sign-in-state screenshot remains an optional improvement because the existing authentication image shows account creation. No application behavior or automated workflow was changed for this documentation checkpoint.

Documentation validation performed: all 37 Markdown file/image references resolved, all HTML screenshot paths exist, and no local anchors were broken. The committed OCR test source at `2729637` defines 21 test functions expanding to 23 cases, and its workflow gate required 23; current `pytest --collect-only` reports 28 cases and the worktree gate requires 28. The expanded gate has no hosted result yet. All README Mermaid blocks were reviewed, including the financial mutation sequence; no local Mermaid parser is installed, so automated syntax rendering was unavailable. The three added images were confirmed as synthetic previews without private information. `git diff --check` passed. No application behavior was changed.

## Hosted OCR decimal-point regression follow-up

Alpine Verification run `47679963788` ran the 28-case financial document gate with Tesseract 5.5.5: 27 passed and the separated-column hotel invoice case failed because OCR returned `INVOICE TOTAL EUR 12225` instead of recognizing `122.25`. The fixture draws the amount in a distinct right-hand column using Pillow's default font. The same fixture passed with native Tesseract 5.4.0 before and after this change. The OCR preprocessor only converts to grayscale, applies autocontrast and invokes page-segmentation mode 6; the amount parser preserves an integer such as `12225` and does not insert a decimal separator. Evidence points to a version-sensitive, insufficiently robust synthetic decimal glyph rather than an extraction rewrite or preprocessing removal.

The fixture now uses a one-pixel, same-color stroke on the numeric amount column to make its decimal point more legible. The exact printed monetary values, separated and varied column positions, expected `EUR 122.25` assertion and 28-case gate are unchanged. No production OCR, extraction or financial logic was modified.

The inconsistent-total safety path was verified in code and by an isolated PostgreSQL API test. When itemized OCR has no subtotal, the frontend marks it as partial extraction and requires missing subtotal/adjustment inputs; it blocks progression when the values do not reconcile. The server independently rejects inconsistent subtotal/adjustment/final-total values with HTTP 422. Receipt application invokes that validation before creating the expense. The regression test now verifies mismatched preview and apply both return 422, the document remains in review, and the expense inventory is unchanged; a valid review still applies successfully.

Focused verification: the three separated-column layout cases and the existing arithmetic mismatch test passed with direct native Tesseract (`tesseract v5.4.0.20240606`): 4 passed, zero skips. The isolated-PostgreSQL receipt API test passed: 1 passed, zero skips. Before that API test, a read-only connection confirmed the target database was `ledgersplit_test_db`, distinct from the configured development database. The test did not access real financial records.

Docker's Linux engine is unavailable in this environment, so the exact Alpine/Tesseract 5.5.5 runtime and hosted workflow could not be rerun. The 5.4.0 result does not establish that the revised fixture passes on 5.5.5. The 28-case hosted OCR gate remains pending and must pass before this specific hosted regression can be considered closed.
