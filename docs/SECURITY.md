# LedgerSplit Security


---

# Security and threat model

Assets include credentials and sessions, account identity, ledger correctness, private receipt and screenshot bytes, payment instructions, recovery links, and operational telemetry.

| Threat and trust boundary | Implemented control and verification path |
| --- | --- |
| User guesses another account or group resource | Generic recovery responses, scoped database queries, membership plus role checks, and owner-only history. Start with `app/api/dependencies.py`, `app/api/financial_reports.py`, and the associated tests. |
| Session theft, CSRF or sign-in replay | Password hashing, revocable PostgreSQL sessions, refresh rotation, trusted-origin checks and Google challenges. Read `app/services/session_service.py`, `app/core/csrf.py` and `app/services/google_challenge_service.py`. |
| Password reset replay or distributed abuse | Hashed expiring single-use tokens, password update and revocation in the same transaction, and Redis-backed rate limits. Recovery links use fragments and keep credentials out of request URLs. See [password recovery](SECURITY.md). |
| Forged client address or cross-workload traffic | Nginx passes authenticated forwarding headers. The API validates the proxy assertion and NetworkPolicy restricts service traffic. The hosted smoke suite checks spoofed addresses and an unauthorized Pod. |
| Forged settlement, concurrent mutation or retry | Participant authorization and recipient confirmation, group/row locking, exact decimal arithmetic, idempotency and audited writes. Synthetic banking events have no ledger authority. |
| Malicious or identifying OCR input | Limit bytes and pixels, normalize images, use fixed OCR command arguments and bounded execution, store privately, expire documents, and require review. Treat extracted text as data. See [financial documents](FINANCIAL_SYSTEM.md). |
| Broker redelivery and worker failure | Atomic outbox, retriable leases, durable inbox, failure records and reconciliation. Recovery preserves PostgreSQL ownership of money and authorization. |
| Disclosure through traces or logs | Approved tracing attributes, generic exception logging in sensitive paths, metadata-only financial events, and separation of ordinary ConfigMap settings from credential references. |
| Image supply chain compromise | Digest-pinned base references, package auditing, secret scanning and required image and manifest gates. See [security remediation](SECURITY.md). |

Residual risks include currently open image findings, recovery-response timing differences, temporary rate-limit lockouts, bounded preferences staleness, small synthetic OCR coverage, and dependence on operator controls for production credentials, retention, network isolation, and backups.

---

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

Set `EMAIL_PROVIDER=brevo` for HTTPS delivery with `BREVO_API_KEY` and a verified `EMAIL_FROM_ADDRESS`. Delivery errors continue to produce a generic warning. See the [V2 cloud runbook](V2_CLOUD_DEPLOYMENT.md#password-recovery-email) for provider tracking settings and delivery verification.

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

---

# LedgerSplit — Security Audit

## 1. Audit Overview

- Audit date: November 28, 2026
- Development branch: `feature/ledgersplit-v2`
- Security scanning tool: Gitleaks v8.30.1
- Objective: Identify accidentally committed credentials and automate future secret detection.

## 2. Sensitive File Protection

The repository was inspected for sensitive filenames across tracked files and locally available Git history.

Verified:

- Backend `.env` is ignored.
- Frontend `.env` is ignored.
- Frontend `.env.local` is ignored.
- Only `.env.example` matched the sensitive filename search.
- No private-key or database-backup filenames matched the audit patterns.

## 3. Secret Scanning Results

| Scan | Scope | Result |
|---|---|---|
| Latest commit | 32.44 KB | No leaks detected |
| Git history | 28 commits, 6.93 MB | No leaks detected |
| Committed source snapshot | 7.01 MB | No leaks detected |

All scans were performed with secret redaction enabled.

## 4. Automated Security Scanning

GitHub Actions workflow:

`.github/workflows/secret-scan.yml`

The workflow is configured to:

- Run on pushes and pull requests.
- Support manual execution.
- Retrieve Git history.
- Scan historical commits.
- Scan the committed source snapshot.
- Redact detected secret values.
- Fail when potential secrets are detected.
- Use read-only repository permissions.

## 5. CI Verification

Two push-triggered workflow executions were verified successfully.

| Run | Duration | Result |
|---|---|---|
| Run #1 | 9 seconds | Success |
| Run #2 | 15 seconds | Success |

The initial Node.js deprecation warning was addressed by upgrading `actions/checkout@v4` to `actions/checkout@v5`.

The second execution completed successfully with no visible warnings.

Verified commit: `b0d0925`

## 6. Security Limitations

Automated secret scanning cannot guarantee that every possible credential or vulnerability has been detected.

The following remain outside the verified scope of this audit:

- Comprehensive application penetration testing.
- Dependency vulnerability scanning.
- Production infrastructure security assessment.
- Pull-request workflow execution verification.
- Mandatory security checks through branch protection.

## 7. Conclusion

No secrets were detected within the scanned Git history or committed source snapshot.

Automated secret scanning has been implemented and verified on the V2 development branch.

The existing V1 branch was not modified during this implementation.

---

# Published Debian image findings

Source: the Trivy table in the [Kubernetes job for baseline CI](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47040327435/job/144027110060). The summary reports **83 OS findings (82 high, one critical)**. The available table contains **81 package/CVE rows across 28 binary packages and 36 distinct advisories**. The two unaccounted entries cannot be identified from this log. The scanner reported no fixed version for the installed release in any visible row. Debian tracker statuses and versions below were checked on December 3, 2026. The first fixed source version in unstable can differ from the current version published in a suite.

| Binary package | Debian source | Installed version | Advisory | Severity | Trivy status | Trixie status | First fixed in unstable | Currently fixed suites |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| libxml2 | libxml2 | `2.12.7+dfsg+really2.9.14-2.1+deb13u3` | [CVE-2026-6653](https://security-tracker.debian.org/tracker/CVE-2026-6653) | CRITICAL | affected | Vulnerable | `2.14.5+dfsg-0.1` | forky, sid `2.15.4+dfsg-1` |
| bsdutils | util-linux | `1:2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| bsdutils | util-linux | `1:2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| bsdutils | util-linux | `1:2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| bsdutils | util-linux | `1:2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libacl1 | acl | `2.3.2-2+b1` | [CVE-2026-54369](https://security-tracker.debian.org/tracker/CVE-2026-54369) | HIGH | affected | Vulnerable | `2.4.0-1` | forky, sid `2.4.0-1` |
| libblkid1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libblkid1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| libblkid1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libblkid1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libcurl4t64 | curl | `8.14.1-2+deb13u7` | [CVE-2026-12064](https://security-tracker.debian.org/tracker/CVE-2026-12064) | HIGH | affected | Vulnerable | `8.21.0~rc3-1` | forky `8.24.0~rc2-1`<br>sid `8.24.0~rc3-1` |
| libcurl4t64 | curl | `8.14.1-2+deb13u7` | [CVE-2026-8458](https://security-tracker.debian.org/tracker/CVE-2026-8458) | HIGH | affected | Vulnerable | `8.21.0~rc2-1` | forky `8.24.0~rc2-1`<br>sid `8.24.0~rc3-1` |
| libexpat1 | expat | `2.9.0-1~deb13u1` | [CVE-2026-113351](https://security-tracker.debian.org/tracker/CVE-2026-113351) | HIGH | affected | Vulnerable | `2.10.0-1` | forky, sid `2.11.0-2` |
| libexpat1 | expat | `2.9.0-1~deb13u1` | [CVE-2026-115506](https://security-tracker.debian.org/tracker/CVE-2026-115506) | HIGH | affected | Vulnerable | `2.10.0-1` | forky, sid `2.11.0-2` |
| libexpat1 | expat | `2.9.0-1~deb13u1` | [CVE-2026-117610](https://security-tracker.debian.org/tracker/CVE-2026-117610) | HIGH | affected | Vulnerable | `2.10.0-1` | forky, sid `2.11.0-2` |
| libexpat1 | expat | `2.9.0-1~deb13u1` | [CVE-2026-118370](https://security-tracker.debian.org/tracker/CVE-2026-118370) | HIGH | affected | Vulnerable | `2.10.0-1` | forky, sid `2.11.0-2` |
| libexpat1 | expat | `2.9.0-1~deb13u1` | [CVE-2026-137992](https://security-tracker.debian.org/tracker/CVE-2026-137992) | HIGH | affected | Vulnerable | `(unfixed)` | No fixed version listed |
| liblastlog2-2 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| liblastlog2-2 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| liblastlog2-2 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| liblastlog2-2 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libmount1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libmount1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| libmount1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libmount1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libncursesw6 | ncurses | `6.5+20250216-2` | [CVE-2025-69720](https://security-tracker.debian.org/tracker/CVE-2025-69720) | HIGH | affected | Vulnerable | `6.6+20251231-1` | forky, sid `6.6+20260608-2` |
| libsmartcols1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libsmartcols1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| libsmartcols1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libsmartcols1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libsqlite3-0 | sqlite3 | `3.46.1-7+deb13u2` | [CVE-2026-119373](https://security-tracker.debian.org/tracker/CVE-2026-119373) | HIGH | affected | Vulnerable | `3.54.1-1` | forky, sid `3.54.1-2` |
| libsqlite3-0 | sqlite3 | `3.46.1-7+deb13u2` | [CVE-2026-119374](https://security-tracker.debian.org/tracker/CVE-2026-119374) | HIGH | affected | Vulnerable | `3.54.1-1` | forky, sid `3.54.1-2` |
| libsqlite3-0 | sqlite3 | `3.46.1-7+deb13u2` | [CVE-2026-119379](https://security-tracker.debian.org/tracker/CVE-2026-119379) | HIGH | affected | Vulnerable | `3.54.1-1` | forky, sid `3.54.1-2` |
| libssl3t64 | openssl | `3.5.9-1~deb13u1` | [CVE-2026-107494](https://security-tracker.debian.org/tracker/CVE-2026-107494) | HIGH | fix_deferred | Vulnerable | `3.6.5-2` | sid `3.6.5-2` |
| libssl3t64 | openssl | `3.5.9-1~deb13u1` | [CVE-2026-124709](https://security-tracker.debian.org/tracker/CVE-2026-124709) | HIGH | fix_deferred | Vulnerable | `3.6.5-2` | sid `3.6.5-2` |
| libsystemd0 | systemd | `257.13-1~deb13u1` | [CVE-2026-16742](https://security-tracker.debian.org/tracker/CVE-2026-16742) | HIGH | affected | Vulnerable | `261.2-1` | forky `262.2-1`<br>sid `263~rc1-2` |
| libtesseract5 | tesseract | `5.5.0-1+b1` | [CVE-2026-73066](https://security-tracker.debian.org/tracker/CVE-2026-73066) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| libtesseract5 | tesseract | `5.5.0-1+b1` | [CVE-2026-88047](https://security-tracker.debian.org/tracker/CVE-2026-88047) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| libtesseract5 | tesseract | `5.5.0-1+b1` | [CVE-2026-88048](https://security-tracker.debian.org/tracker/CVE-2026-88048) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| libtesseract5 | tesseract | `5.5.0-1+b1` | [CVE-2026-88051](https://security-tracker.debian.org/tracker/CVE-2026-88051) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| libtesseract5 | tesseract | `5.5.0-1+b1` | [CVE-2026-88052](https://security-tracker.debian.org/tracker/CVE-2026-88052) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| libtesseract5 | tesseract | `5.5.0-1+b1` | [CVE-2026-88053](https://security-tracker.debian.org/tracker/CVE-2026-88053) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| libtiff6 | tiff | `4.7.0-3+deb13u3` | [CVE-2026-52490](https://security-tracker.debian.org/tracker/CVE-2026-52490) | HIGH | affected | Vulnerable | `4.7.2-1` | forky, sid `4.7.2-1` |
| libtinfo6 | ncurses | `6.5+20250216-2` | [CVE-2025-69720](https://security-tracker.debian.org/tracker/CVE-2025-69720) | HIGH | affected | Vulnerable | `6.6+20251231-1` | forky, sid `6.6+20260608-2` |
| libudev1 | systemd | `257.13-1~deb13u1` | [CVE-2026-16742](https://security-tracker.debian.org/tracker/CVE-2026-16742) | HIGH | affected | Vulnerable | `261.2-1` | forky `262.2-1`<br>sid `263~rc1-2` |
| libuuid1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libuuid1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| libuuid1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libuuid1 | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| libx11-6 | libx11 | `2:1.8.12-1` | [CVE-2026-88806](https://security-tracker.debian.org/tracker/CVE-2026-88806) | HIGH | affected | Vulnerable | `2:1.8.14-1` | forky, sid `2:1.8.14-1` |
| libxml2 | libxml2 | `2.12.7+dfsg+really2.9.14-2.1+deb13u3` | [CVE-2026-74860](https://security-tracker.debian.org/tracker/CVE-2026-74860) | HIGH | affected | Vulnerable | `2.15.3+dfsg-1` | forky, sid `2.15.4+dfsg-1` |
| libxml2 | libxml2 | `2.12.7+dfsg+really2.9.14-2.1+deb13u3` | [CVE-2026-86138](https://security-tracker.debian.org/tracker/CVE-2026-86138) | HIGH | affected | Vulnerable | `2.15.4+dfsg-1` | forky, sid `2.15.4+dfsg-1` |
| libxml2 | libxml2 | `2.12.7+dfsg+really2.9.14-2.1+deb13u3` | [CVE-2026-86140](https://security-tracker.debian.org/tracker/CVE-2026-86140) | HIGH | affected | Vulnerable | `2.15.4+dfsg-1` | forky, sid `2.15.4+dfsg-1` |
| libxml2 | libxml2 | `2.12.7+dfsg+really2.9.14-2.1+deb13u3` | [CVE-2026-86142](https://security-tracker.debian.org/tracker/CVE-2026-86142) | HIGH | affected | Vulnerable | `2.15.4+dfsg-1` | forky, sid `2.15.4+dfsg-1` |
| libxml2 | libxml2 | `2.12.7+dfsg+really2.9.14-2.1+deb13u3` | [CVE-2026-86143](https://security-tracker.debian.org/tracker/CVE-2026-86143) | HIGH | affected | Vulnerable | `2.15.4+dfsg-1` | forky, sid `2.15.4+dfsg-1` |
| libxml2 | libxml2 | `2.12.7+dfsg+really2.9.14-2.1+deb13u3` | [CVE-2026-86144](https://security-tracker.debian.org/tracker/CVE-2026-86144) | HIGH | affected | Vulnerable | `2.15.4+dfsg-1` | forky, sid `2.15.4+dfsg-1` |
| libxrender1 | libxrender | `1:0.9.12-1` | [CVE-2026-88807](https://security-tracker.debian.org/tracker/CVE-2026-88807) | HIGH | affected | Vulnerable | `1:0.9.13-1` | forky, sid `1:0.9.13-1` |
| login | util-linux | `1:4.16.0-2+really2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| login | util-linux | `1:4.16.0-2+really2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| login | util-linux | `1:4.16.0-2+really2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| login | util-linux | `1:4.16.0-2+really2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| mount | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| mount | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| mount | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| mount | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| ncurses-base | ncurses | `6.5+20250216-2` | [CVE-2025-69720](https://security-tracker.debian.org/tracker/CVE-2025-69720) | HIGH | affected | Vulnerable | `6.6+20251231-1` | forky, sid `6.6+20260608-2` |
| openssl | openssl | `3.5.9-1~deb13u1` | [CVE-2026-107494](https://security-tracker.debian.org/tracker/CVE-2026-107494) | HIGH | fix_deferred | Vulnerable | `3.6.5-2` | sid `3.6.5-2` |
| openssl | openssl | `3.5.9-1~deb13u1` | [CVE-2026-124709](https://security-tracker.debian.org/tracker/CVE-2026-124709) | HIGH | fix_deferred | Vulnerable | `3.6.5-2` | sid `3.6.5-2` |
| openssl-provider-legacy | openssl | `3.5.9-1~deb13u1` | [CVE-2026-107494](https://security-tracker.debian.org/tracker/CVE-2026-107494) | HIGH | fix_deferred | Vulnerable | `3.6.5-2` | sid `3.6.5-2` |
| openssl-provider-legacy | openssl | `3.5.9-1~deb13u1` | [CVE-2026-124709](https://security-tracker.debian.org/tracker/CVE-2026-124709) | HIGH | fix_deferred | Vulnerable | `3.6.5-2` | sid `3.6.5-2` |
| perl-base | perl | `5.40.1-6+deb13u1` | [CVE-2026-9538](https://security-tracker.debian.org/tracker/CVE-2026-9538) | HIGH | fix_deferred | Vulnerable | `5.42.3-1` | forky, sid `5.44.0-3` |
| tesseract-ocr | tesseract | `5.5.0-1+b1` | [CVE-2026-73066](https://security-tracker.debian.org/tracker/CVE-2026-73066) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| tesseract-ocr | tesseract | `5.5.0-1+b1` | [CVE-2026-88047](https://security-tracker.debian.org/tracker/CVE-2026-88047) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| tesseract-ocr | tesseract | `5.5.0-1+b1` | [CVE-2026-88048](https://security-tracker.debian.org/tracker/CVE-2026-88048) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| tesseract-ocr | tesseract | `5.5.0-1+b1` | [CVE-2026-88051](https://security-tracker.debian.org/tracker/CVE-2026-88051) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| tesseract-ocr | tesseract | `5.5.0-1+b1` | [CVE-2026-88052](https://security-tracker.debian.org/tracker/CVE-2026-88052) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| tesseract-ocr | tesseract | `5.5.0-1+b1` | [CVE-2026-88053](https://security-tracker.debian.org/tracker/CVE-2026-88053) | HIGH | affected | Vulnerable | `5.5.4-1` | forky, sid `5.5.4-1` |
| util-linux | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| util-linux | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | affected | Vulnerable | `2.42.4-1` | forky, sid `2.42.4-1` |
| util-linux | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |
| util-linux | util-linux | `2.41.5-0+deb13u1` | [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | affected | Vulnerable | `2.42.3-1` | forky, sid `2.42.4-1` |

---

# Security remediation checkpoint

Baseline is published commit `554f67ce9ef49603e9f2ebb96fef6027a84ec379`. Backend and frontend jobs passed. The Kubernetes job passed runtime acceptance, Playwright, observability and synthetic load, then failed its required scan step. The separate secret scan passed. [Baseline CI](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47040327435) [Secret scan](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47040327363)

## Backend image

Trivy's summary reported 83 operating-system findings (82 high and one critical), zero high or critical Python findings, and zero high or critical frontend image findings. The retained table exposes 81 package/CVE rows, covering 28 binary packages and 36 distinct CVEs. The inventory records every visible row and links directly to Debian's release-specific status and fixes. Two rows remain unrecoverable from the available baseline log. The updated workflow preserves machine-readable reports and image IDs and sizes for future runs. [Finding inventory](SECURITY.md)

**Critical CVE-2026-6653.** The installed Trixie binary `libxml2` version is `2.12.7+dfsg+really2.9.14-2.1+deb13u3`. Debian records the stable package as vulnerable with no planned DSA for this issue, the first fixed unstable source version as `2.14.5+dfsg-0.1`, and Forky and Sid as fixed at `2.15.4+dfsg-1`. The OCR CLI pulls in libarchive, which depends on libxml2. The application supplies a normalized PNG and uses a system-installed OCR model. That narrows this particular application input path but supplies no basis for accepting the vulnerable package. [Debian tracker](https://security-tracker.debian.org/tracker/CVE-2026-6653) [Tesseract CLI dependencies](https://packages.debian.org/trixie/tesseract-ocr) [Libarchive dependencies](https://packages.debian.org/trixie/libarchive13t64)

The backend installs the distro OCR CLI and English data directly. The CLI brings in libtesseract, Leptonica, curl, Cairo, Pango, libarchive and font libraries. Cairo links X11 and Xrender. Leptonica uses TIFF. Expat, SQLite, OpenSSL and ncurses are also relevant to the Python base's standard-library build and retained shared libraries. Util-linux, login, ACL, systemd libraries and Perl are distribution-level findings. Several rows share one source advisory across different packages. For those base components a complete image dependency graph is still needed before deciding what can be safely removed. [Python image build recipe](https://github.com/docker-library/python/blob/master/3.14/slim-trixie/Dockerfile) [Cairo dependencies](https://packages.debian.org/trixie/libcairo2) [Leptonica dependencies](https://packages.debian.org/trixie/libleptonica6)

| Candidate | Security and support | Compatibility, size, performance and reproducibility implications |
| --- | --- | --- |
| Debian 13 Trixie, official Python slim, distro OCR | Stable with ongoing Debian support. All visible advisories still affect the checked Trixie versions. | Existing glibc and Python 3.14 workflow preserves proven wheels and OCR behavior. Digest pins the starting image. Live apt upgrades are time-dependent. No current evidence supports selecting this as a fixed image. |
| Debian 12 Bookworm, official Python slim | Oldstable LTS. Published Debian versions remain affected by the critical XML advisory and by the cited Tesseract advisory. | glibc and familiar tooling, with older OCR and a shorter remaining support window. A switch creates new measurement work without addressing known blockers. |
| Debian Forky or Sid | Newer XML and OCR are fixed for listed cases. Expat CVE-2026-137992 is still unfixed in both checked suites, and the two OpenSSL entries were fixed in Sid while Forky remained vulnerable. | Testing or unstable brings rolling ABI and package changes, plus a different security servicing model. Snapshot pinning helps reproduction but freezes the package set. Mixing these packages into Trixie risks ABI drift. |
| Ubuntu 26.04 LTS, Python 3.14 and Ubuntu OCR | Canonical marks Resolute unaffected by CVE-2026-6653. Canonical lists the cited OCR fix in ESM Apps. The public package index still shows Tesseract `5.5.0-1build1` in Universe. | A plausible glibc candidate. Requires verifying Python patch version, wheel compatibility, availability of all fixes through an authorized repository, and image size, OCR and latency on an actual image. No Ubuntu Pro dependency was introduced. |
| Alpine 3.24, official Python Alpine | Alpine publishes a stable lifecycle. Alpine Edge offers Tesseract 5.5.5, while the stable 3.24 packaging uses 5.5.2. A newer edge package alone does not establish stable support or a clean scan. | Smaller base is plausible. musl changes wheel selection for psycopg-binary, Pillow, cffi, httptools, watchfiles, pydantic-core and other native dependencies. Require binary-only resolution on each supported architecture or reproducible source builds. The final image size and CPU cost need measurement. |
| Stable glibc base with scoped upstream OCR build | Release-pinned Tesseract and trusted language data could remove the optional libarchive and curl paths. Verify that no other installed path reintroduces libxml2. This cannot independently fix every base-image advisory. | Best isolated experiment for the critical dependency path. Requires verified source and model digests, an out-of-runtime toolchain, library inventory, patch ownership, and comparison to the existing OCR fixtures. Scan native components and retain their provenance. |
| Wolfi-based minimal runtime | Public starter Python images and a Tesseract image SBOM are available. A supported and reproducible combined package set for the required Python and OCR versions remains to be verified. | glibc reduces the wheel migration risk. The default minimal Python variant changes shell, user and startup assumptions. Evaluate whether a compatible free package set can be pinned before measuring actual size or runtime behavior. |

Sources: [Debian releases](https://www.debian.org/releases/) [Ubuntu XML advisory](https://ubuntu.com/security/CVE-2026-6653) [Ubuntu OCR advisory](https://ubuntu.com/security/CVE-2026-73066) [Ubuntu OCR package](https://packages.ubuntu.com/resolute/graphics/tesseract-ocr) [Alpine support lifecycle](https://alpinelinux.org/releases/) [Alpine stable OCR recipe](https://raw.githubusercontent.com/alpinelinux/aports/3.24-stable/community/tesseract-ocr/APKBUILD) [Alpine Edge OCR package](https://pkgs.alpinelinux.org/package/edge/community/x86_64/tesseract-ocr) [Tesseract build options](https://github.com/tesseract-ocr/tesseract/blob/main/CMakeLists.txt) [Wolfi Python variants](https://images.chainguard.dev/directory/image/python/overview) [Wolfi OCR SBOM](https://images.chainguard.dev/directory/image/tesseract/sbom)

PyPI release metadata showed CPython 3.14 or stable-ABI musllinux and manylinux wheels for both x86-64 and ARM64 for ten sampled pins: argon2-cffi-bindings, cffi, httptools, psycopg-binary, pydantic-core, PyYAML, watchfiles, websockets, msgpack and Pillow. This verifies wheel publication for the sample. Transitive resolution and actual imports still need an image build. [psycopg-binary files](https://pypi.org/project/psycopg-binary/3.3.6/#files) [Pillow files](https://pypi.org/project/Pillow/13.0.0/#files) [pydantic-core files](https://pypi.org/project/pydantic-core/2.50.1/#files)

No runtime dependency was changed. The existing image already avoids apt recommendations and strips pip. No OS package removal was verified safe. The supported options for the owner are to authorize a disposable hosted candidate comparison or wait for supported distro fixes and rescan. A comparison should build each candidate from verified digests, report native package and wheel resolution and complete security results, measure final image size and cold startup, compare clean, partial, and low-confidence synthetic OCR output and timing under the same CPU limits, and rerun the service-backed and browser gates before selection.

## Kubernetes

| Workload | Writable path after hardening |
| --- | --- |
| PostgreSQL | Existing PVC at `/var/lib/postgresql` and bounded `/run/postgresql` for Unix sockets and entrypoint ownership setup |
| Redis | Existing `/data` PVC for persistence and AOF rewrites |
| Kafka | Existing data PVC, bounded generated configuration at `/opt/kafka/config`, and bounded `/tmp` for JVM scratch and broker logs |
| Mailpit | Bounded `/tmp` for transient message storage, with explicit non-root identity |
| Grafana | Existing `/var/lib/grafana` volume for SQLite and Grafana data |
| Jaeger | No added mount for the existing in-memory profile |

The static validator now checks regular and init-container root policies. Existing OCR and heartbeat scratch, Nginx scratch and migration settings continue through the same workload definitions. The hosted OCR fixture container now also uses a read-only root with bounded scratch. NetworkPolicy and migration ordering are untouched. Standalone checksum-verified Trivy 0.69.3 passed `trivy config --severity HIGH,CRITICAL --exit-code 1 k8s`, returning zero high or critical findings across 14 Kubernetes configuration files. The updated upstream checks bundle skipped an unrelated AWS CloudFront rule that requires Trivy 0.72.0. Kubernetes runtime compatibility still needs a new hosted run. [PostgreSQL entrypoint](https://github.com/docker-library/postgres/blob/master/docker-entrypoint.sh) [Kafka startup](https://github.com/apache/kafka/blob/4.1.1/docker/jvm/launch)

**KSV-0109 false positive.** The baseline scanner identified precisely `ACCESS_TOKEN_EXPIRE_MINUTES` and `PASSWORD_RESET_URL_BASE` in `ledgersplit-config`. The former is the literal integer duration `30`, parsed as an integer. The latter is `http://localhost:8080/reset-password`, a public development route with no credentials, query or fragment. The email service adds the single-use token separately when generating the user link. Both settings moved to the API Deployment as ordinary environment literals, where they are used. Workers retain the existing default token lifetime. Credential references stay in Secrets and no rule exception was added. [Baseline scanner output](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47040327435/job/144027110060) [Configuration](../app/core/config.py) [Email link builder](../app/services/email_service.py)

## Current security checkpoint — December 3, 2026

The canonical backend Dockerfile now uses Alpine Linux with
Python 3.14.7 and source-built Tesseract 5.5.5.

The runtime migration was committed in `1ee2e33`.

The latest hosted CI and Alpine verification passed their
configured security gates. The Alpine runtime also passed
the complete 916-test backend regression.

Earlier Debian findings in this document are historical.
Passing a vulnerability scan does not guarantee the absence
of vulnerabilities. Continued dependency and upstream OCR
advisory monitoring remains necessary.
