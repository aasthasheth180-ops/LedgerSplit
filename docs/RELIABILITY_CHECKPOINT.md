# Reliability checkpoint

[The earlier load study](PERFORMANCE.md) supplies historical observations. It used a different application and workload state. A fresh baseline and repeat are needed before comparing performance of the current checkpoint.

## Measurement protocol

1. After runtime approval, use only the isolated synthetic load environment. Record the tested Git SHA, image identities, resource limits, pool settings, dependencies, workload and ramp duration. Measure host and container memory before starting.
2. Warm the application. Run repeatable steady-state loads plus a separate shared-group write contention trial. Export Locust with `--csv <new-run-prefix>` and report `python -m scripts.locust_summary <new-run-prefix>_stats.csv`. Use matching duration, users, arrival rates and synthetic fixture sizes for comparisons.
3. Correlate p50/p95/p99, requests per second and error rate with CPU, memory, SQL pool waits and broker backlog. Inspect PostgreSQL query plans on isolated fixtures for group balances, outbox selection and reconciliation. Use read-only `EXPLAIN` first. Measure connection demand across replicas and workers before changing pool limits. Check Redis hit/miss behavior, expiry and fallbacks.
4. Verify balance invariants, duplicate handling and authorization after every experiment. Change one variable at a time. Leave existing CSVs and data untouched.

## Recovery verification

| Exercise | Evidence to collect |
| --- | --- |
| API and worker restart | Readiness transition, session and ledger persistence, resumed work and no extra financial effects |
| PostgreSQL outage and restore | Readiness drops and writes fail atomically. Restore a dump into a fresh synthetic database and run Alembic checks and reconciliation there |
| Redis outage | Existing fallback and recovery behavior, with expired sessions still rejected |
| Kafka outage | Outbox remains in PostgreSQL, backlog clears after recovery, duplicate delivery stays idempotent |
| Concurrent writes and repeated settlement | Exact post-run balances, no duplicate settlement and matching audit entries |
| Alerts and proxy boundary | Trigger and resolve alerts at each outage. Record scrape targets, firing state, recovery and sanitized trace correlation. Verify forged forwarding and direct bypass attempts |

Hosted run [47034400734](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47034400734) verified worker and backend rollouts, rollback, PostgreSQL restart and synthetic group persistence. The next run adds an isolated dump and restore, concurrent duplicate group requests during Redis and Kafka interruption, outbox drain verification and a three-user, 45-second Locust baseline. Record that baseline before selecting any optimization. The smoke test does not establish general capacity or production recovery.

Hosted run [47036221789](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47036221789) restored the database dump into a separate synthetic database and verified the restored fixture. Four concurrent duplicate group requests returned the same group ID. The outage probe then failed its outbox count assertion before checking drain. Group creation deliberately emits two events, `group.created` and `group.member_added`. The corrected probe checks both expected sequences through outbox and inbox, which also catches unexpected extra records.

The three-user, 45-second baseline's final Locust table recorded 75 requests, zero failures, 1.69 requests/s, p50 10 ms, p95 130 ms and p99 140 ms. The periodically written CSV captured 74 requests with the same displayed throughput and percentiles. The six login and registration requests were the slowest request types. With so few users and samples, the tail percentiles include startup operations and give no basis for altering the SQL pool or password hashing. A repeat with the same workload and read-only query plans is scheduled in the next run.

The same hosted workload in [run 47038289245](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47038289245) finished with 75 requests, zero failures, 1.68 requests/s, p50 9 ms, p95 85 ms and p99 200 ms in the final console table. The variance in tail latency across the two samples does not establish a performance improvement. The runner saw 16 database connections at the query-plan snapshot against a maximum of 100. PostgreSQL chose an expense index scan and a sequential scan plus sort for the small outbox sample. No production-scale conclusion or index change follows from those plans.

The same run verified the restored synthetic checkpoint and the Redis/Kafka outage exercise. Four concurrent duplicate requests resolved to one group. Both expected event sequences remained durable and appeared in the inbox after Kafka recovered. Live database alert firing and recovery still need a corrected monitoring run.
