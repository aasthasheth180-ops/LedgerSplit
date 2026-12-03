# Rebuild LedgerSplit independently

Build each lab in a scratch project with synthetic users and records. Before opening the reference, draw the request and transaction boundaries, write failing tests, implement the smallest behavior, and record the commands and outcomes. Compare your design against the linked LedgerSplit implementation at the end.

Use the [file-by-file source guide](SOURCE_GUIDE.md) to navigate the reference implementation, then work through the [interview exercises](INTERVIEW_PRACTICE.md) and [portfolio workshop](PORTFOLIO.md).

| Lab | Build independently | Passing demonstration and reference |
| --- | --- | --- |
| 1. Terminal, Python, and HTTP | Set up a virtual environment and Git branch. Expose an in-memory FastAPI health route and one typed create/read route. | HTTP validation rejects invalid input and tests explain 200, 201 and 422. Read `app/main.py` and `app/schemas/`. |
| 2. PostgreSQL and migrations | Create users, groups and memberships with explicit keys and uniqueness constraints. Run the schema on an isolated database. | Repeat an insert and show a uniqueness failure. Roll back a failed write and check migration head. Read `app/db/database.py` and `alembic/versions/`. |
| 3. Identity and recovery | Implement password hashes, authenticated session rotation, a generic recovery response, and expiring hashed single-use tokens. | Two simultaneous reset attempts produce one successful update. Fault injection rolls back the password and session revocations. Read `session_service.py` and `password_reset_service.py`. |
| 4. Financial rules | Represent money in integer minor units or exact decimals. Post expense and splits, then compute net balance and settlement suggestions. | Allocate 701 cents over three equal weights, conserve the amount, and show deterministic ties. Reject a non-member, duplicate retries with changed intent, and invalid currency. Read `ledger_service.py`, `expense_service.py` and `settlement_service.py`. |
| 5. Browser UI | Build authenticated group, expense and balance screens using a typed API client. Add bounded loading, empty and failure states. | One browser test creates an expense and verifies the balance after reload. A second exercises a failed request and a retry. Read `frontend/src/` and the Playwright tests. |
| 6. Redis | Add a distributed throttle and cache-aside for preferences. Define failure semantics independently for each. | Concurrent requests share an atomic limit, a stale fill cannot overwrite a newer generation, and policy remains in force when Redis fails. Read `app/core/rate_limit.py` and `app/core/cache.py`. |
| 7. Distributed delivery | Add outbox and inbox tables, sequence events by group, and deliver via a local broker once authorized. | Inject failures before and after publish acknowledgement, replay, and show a single consumer effect per event. Read `financial_delivery_service.py`. |
| 8. Audit, reconciliation and OCR | Add an append-only audit trail, detect mismatches, import bounded synthetic receipt images, and make review explicit. | Show conserved splits after correction, expiry and retry behavior, and no ledger write before recipient confirmation. Read `financial_reconciliation_service.py` and `document_service.py`. |
| 9. Operations | Add readiness, a migration Job, restricted networking, structured telemetry and a backup/restore drill. | Compare a healthy rollout, a failed migration and a recovery. Prove an alert clears and a restored synthetic ledger matches the original. Read `scripts/k8s_deploy.py`, `scripts/k8s_smoke.py` and `monitoring/`. |

## Terminal and debugging exercises

```powershell
git status --short --branch
git log -8 --oneline
rg -n 'with_for_update|idempotency' app/services tests
.venv/Scripts/python.exe -m compileall -q app scripts
.venv/Scripts/python.exe -m scripts.k8s_validate local ci monitoring
docker compose --env-file .env.docker config --quiet
npm.cmd --prefix frontend run test
npm.cmd --prefix frontend run build
```

1. **Trace an authorization failure.** Find a test for a non-member, identify the router dependency, and predict whether the request reaches the transaction. Run only the selected test after verifying isolation. Explain what a log can show without exposing credentials.
2. **Debug a stale cache fill.** Sketch a read, write and invalidation in three columns. Use synchronization barriers in a scratch concurrency test to reproduce ordering. Compare observed generation and return value with the expected timeline.
3. **Debug financial replay.** Trace one event across the outbox, publish acknowledgement and inbox. Stop the scratch worker between commit and acknowledgement. Compare synthetic event identifiers, persisted rows and counters. Predict whether reconciliation will run again.
4. **Debug a manifest regression.** Render the disposable profile locally. In a scratch branch remove one workload’s read-only flag and verify the static validator fails with that workload. Explain how a successful render differs from a successful rollout.
5. **Investigate OCR accuracy.** Compare the clean, partial and low-contrast synthetic fixtures. Record total recognition, item completeness, ambiguity, and timeout. Separate recognition quality from commit correctness.

## Capstone rubric

Produce a reproducible setup, diagrams, a complete transaction walkthrough, focused failure and concurrency tests, and a restore record. Demonstrate each invariant with an expected output and an observed output. Explain one alternative you rejected and one limitation that your measurements leave unresolved.
