# LedgerSplit V2 — fixed 12-phase roadmap

This handover reconstructs the agreed roadmap from project history. Inspect existing repository documentation and reconcile missing details with the owner; do not silently remove requirements or invent completed features. Phases 3 and 4 are executed together while retaining distinct acceptance criteria.

## 1. Password recovery testing — complete for local development
Secure token lifecycle, expiry, invalidation, session revocation, concurrency and atomic rollback. Historical baseline 395 tests.

## 2. Observability and monitoring — complete for local development
Prometheus, Grafana (11 panels), request/error/latency/throughput, DB pool/readiness, structured JSON logs, request/trace IDs, OpenTelemetry/Jaeger, sensitive trace filtering, six firing alert tests, backend and database outage/recovery, docs/OBSERVABILITY.md. Historical baseline 459 tests. External notifications and production monitoring security remain future verification items.

## 3. Redis and authentication security — complete for local development
3.1 authentication audit; 3.2 Docker Redis; 3.3 Python client/config; 3.4 distributed rate limiting (all four verified complete); 3.5 login brute-force protection; 3.6 password reset abuse prevention; 3.7 cache-aside; 3.8 expiration/invalidation; 3.9 Redis outage handling; 3.10 automated security/concurrency tests; 3.11 regression/docs/push (push requires approval).

## 4. Complete password recovery with email and frontend — complete for local development
Audit existing service, forgot/reset API, email delivery and template, forgot/reset frontend, end-to-end workflow, security and regression. Prefer local mail catcher and configurable provider; do not claim real external delivery unless tested. Generic responses for unknown/existing accounts, token expiry/single-use, atomic password update and session revocation, no token leakage, safe reset URL configuration, responsive UI and validation/error/loading states.

### Combined phases 3–4 execution order (21 tasks, locally complete)
1. Authentication audit (done)
2. Redis Docker installation (done)
3. Redis client/config (done)
4. Distributed rate limiting (done)
5. Login brute-force protection (done)
6. Audit password recovery service
7. Password reset abuse prevention
8. Forgot-password API
9. Email delivery service
10. Reset email template
11. Reset-password API
12. Forgot-password frontend
13. Reset-password frontend
14. Complete email-to-reset workflow
15. Cache-aside
16. Cache expiry/invalidation
17. Redis outage handling
18. Automated security/concurrency tests
19. End-to-end recovery tests
20. Full regression
21. Documentation and Git checkpoint complete. Further pushes require owner approval.

## 5. Kafka and distributed systems — complete for local development
Local Kafka, transactional outbox tied to DB transactions, event contracts/versioning, idempotent consumers, retries/backoff, dead-letter handling, replay and recovery, observability. Test duplicate delivery, ordering assumptions, crashes and rollback. Do not claim exactly-once across DB and broker without proof.

## 6. Financial audit and reconciliation — complete for local development
Append-only financial audit trail, actor and correlation metadata, reconciliation against authoritative ledger, discrepancy detection and reporting, idempotency and concurrency tests. Preserve financial invariants and authorization; document correction workflow and limitations.

Combined checkpoint: 811 backend tests and 116 frontend tests passed, with zero skips. Local Kafka uses a single broker with at-least-once delivery. Historical audit entries record opening state with limited provenance. See [PROGRESS.md](PROGRESS.md) for acceptance evidence and limitations.

## 7. AI receipt and payment screenshot processing — complete for local development
Receipt OCR/extraction, item and quantity splits, tax/discount/tip allocation, exact totals, user review/correction, confidence and duplicate detection. Payment screenshot OCR with duplicate detection; recipient confirmation required before marking received/settled. Zelle recipient-provided details or QR assistance only; mock banking provider for simulated events and future authorized integration design. No real bank integration claims. Prefer free/local OCR; validate upload type/size, privacy and malicious input, test arithmetic and authorization.

- Scan receipts with AI-assisted OCR and extract merchant, date, item, quantity and price. Let users manually correct extracted data.
- Support item-wise and quantity-wise expense splitting and shared item allocation across multiple users. Allocate tax, discounts and tips proportionally with exact monetary rounding that preserves the receipt total.
- Scan payment screenshots with OCR. Extract payment reference, amount and date where available, detect duplicate evidence and match evidence against pending payment requests. Evidence is non-authoritative. Require recipient confirmation before financial settlement.
- Provide bank and Zelle payment assistance using recipient-provided details and supported QR mechanisms. Clearly label transactions from the mock banking provider as simulated. Build extensible provider interfaces for future authorized banking API integration.

## 8. Kubernetes
Local development cluster if available, manifests, deployments/services, configuration and secret references, probes, resource limits, migration strategy, persistent data strategy and rollout/recovery tests. No paid cluster or production deployment without approval.

## 9. CI/CD
Automated lint/typecheck/test/build, isolated PostgreSQL and Redis test services, migration checks, security checks and reproducible artifacts. Document workflow permissions and secrets. Deployment gates require owner approval; do not enable automatic production release without permission.

## 10. Production features and UI
Audit existing product flows before expanding. Coherent responsive design, authentication/recovery, dashboard, groups, expenses, splits, payment requests/confirmations/settlements, receipts and audit views, accessible loading/empty/error states. Preserve existing design and request approval for major UX changes. Verify end-to-end integration.

## 11. Reliability and performance
Measured load tests with reproducible environment and baseline, latency/throughput/error metrics, DB query/index/pool review, cache behavior, outage/recovery, concurrency and failure injection. Record limitations; no invented scale claims. Production proxy/security review and alert recovery verification.

## 12. Final project documentation

README, architecture and data-flow diagrams, API and database documentation, setup instructions, operational runbooks, security model, engineering tradeoffs and alternatives, reproducible test evidence, and documented limitations. Reconcile all phase acceptance criteria against verified results before final publication. Personal learning and interview preparation are maintained separately from the repository.