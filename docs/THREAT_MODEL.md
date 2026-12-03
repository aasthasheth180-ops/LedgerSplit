# Security and threat model

Assets include credentials and sessions, account identity, ledger correctness, private receipt and screenshot bytes, payment instructions, recovery links, and operational telemetry.

| Threat and trust boundary | Implemented control and verification path |
| --- | --- |
| User guesses another account or group resource | Generic recovery responses, scoped database queries, membership plus role checks, and owner-only history. Start with `app/api/dependencies.py`, `app/api/financial_reports.py`, and the associated tests. |
| Session theft, CSRF or sign-in replay | Password hashing, revocable PostgreSQL sessions, refresh rotation, trusted-origin checks and Google challenges. Read `app/services/session_service.py`, `app/core/csrf.py` and `app/services/google_challenge_service.py`. |
| Password reset replay or distributed abuse | Hashed expiring single-use tokens, password update and revocation in the same transaction, and Redis-backed rate limits. Recovery links use fragments and keep credentials out of request URLs. See [password recovery](PASSWORD_RECOVERY.md). |
| Forged client address or cross-workload traffic | Nginx passes authenticated forwarding headers. The API validates the proxy assertion and NetworkPolicy restricts service traffic. The hosted smoke suite checks spoofed addresses and an unauthorized Pod. |
| Forged settlement, concurrent mutation or retry | Participant authorization and recipient confirmation, group/row locking, exact decimal arithmetic, idempotency and audited writes. Synthetic banking events have no ledger authority. |
| Malicious or identifying OCR input | Limit bytes and pixels, normalize images, use fixed OCR command arguments and bounded execution, store privately, expire documents, and require review. Treat extracted text as data. See [financial documents](FINANCIAL_DOCUMENTS.md). |
| Broker redelivery and worker failure | Atomic outbox, retriable leases, durable inbox, failure records and reconciliation. Recovery preserves PostgreSQL ownership of money and authorization. |
| Disclosure through traces or logs | Approved tracing attributes, generic exception logging in sensitive paths, metadata-only financial events, and separation of ordinary ConfigMap settings from credential references. |
| Image supply chain compromise | Digest-pinned base references, package auditing, secret scanning and required image and manifest gates. See [security remediation](SECURITY_REMEDIATION.md). |

Residual risks include currently open image findings, recovery-response timing differences, temporary rate-limit lockouts, bounded preferences staleness, small synthetic OCR coverage, and dependence on operator controls for production credentials, retention, network isolation, and backups.
