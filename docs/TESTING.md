# LedgerSplit Testing and Reliability


---

# LedgerSplit — Performance Testing

## Objective

Evaluate API performance, concurrent request handling, database connection management, and application stability under increasing user load.

## Testing Environment

- FastAPI, SQLAlchemy and PostgreSQL
- Docker Compose
- Locust 2.47.0
- Isolated testing environment on localhost:8081
- Separate PostgreSQL database volume
- Synthetic user accounts

## Benchmark Results

| Users | Requests | Failures | Error Rate | Mean Latency | P95 | Requests/sec |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 16 | 0 | 0% | 249 ms | 2700 ms | 0.57 |
| 10 | 303 | 0 | 0% | 128 ms | 210 ms | 5.13 |
| 50 | 1355 | 0 | 0% | 265 ms | 1500 ms | 22.75 |
| 100 — Initial | 162 | 22 | 13.58% | 20038 ms | 35000 ms | 3.63 |
| 100 — Diagnostic | 132 | 32 | 24.24% | 15033 ms | 36000 ms | 3.04 |
| 100 — Optimized | 1401 | 0 | 0% | 2397 ms | 8400 ms | 23.52 |

## Bottleneck Investigation

The initial 100-user benchmark produced HTTP 500 errors and response times exceeding 30 seconds.

Structured exception logging revealed repeated TimeoutError exceptions. SQLAlchemy connection pool exhaustion was identified as the leading hypothesis based on the timeout duration and default connection limits.

## Optimization

| Configuration | Before | After |
|---|---:|---:|
| Pool size | 5 | 20 |
| Maximum overflow | 10 | 10 |
| Maximum connections per engine | 15 | 30 |
| Pool timeout | 30 seconds | 30 seconds |

PostgreSQL's configured maximum connection count was 100.

Password hashing, authorization, financial transaction handling and idempotency safeguards remained unchanged.

## Results

The optimized 100-user benchmark achieved:

- 1,401 successful requests
- Zero observed request failures
- Approximately 88% lower aggregate mean latency
- Approximately 76% lower P95 latency
- 100 successful registrations, logins and group creations
- 170 successful expense creation requests
- No exception errors observed in the backend logs
- 11 passing targeted database and concurrency regression tests

## Reproducing the Benchmark

```powershell
python -m pip install -r requirements-load.txt

docker compose -p ledgersplit-load --env-file .env.docker -f compose.yaml -f compose.load.yaml up -d --build

python -m locust -f scripts/locustfile.py --headless --host http://localhost:8081 -u 100 -r 10 -t 60s --html performance/results/load_100_optimized.html
```

Verify application readiness before running the benchmark. If Nginx returns HTTP 502 after backend recreation, verify backend health and restart the isolated frontend container.

## Limitations

- Results represent short-duration local benchmarks, not production capacity guarantees.
- Registration and login operations remain relatively expensive under heavy load.
- The workload includes account registration and group creation, rather than exclusively steady-state traffic.
- The failed and successful runs have different completed request distributions.
- Locust-reported throughput may use different request observation intervals.
- The exact source of the timeout exceptions was not independently established.
- Shared-group financial contention is evaluated separately through concurrency tests.
- Connection pool limits must be reconsidered when increasing backend workers or deployment replicas.
- Longer-duration testing and production infrastructure benchmarking remain future work.

---

# Reliability checkpoint

[The earlier load study](TESTING.md) supplies historical observations. It used a different application and workload state. A fresh baseline and repeat are needed before comparing performance of the current checkpoint.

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

[Run 47040327435](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47040327435) passed the Prometheus rule fixtures and observed the live database alert fire and clear on recovery. It repeated the three-user workload with tracing enabled, as in the first sample. The final Locust table recorded 73 requests, zero failures, 1.64 requests/s, and p50/p95/p99 of 10/100/120 ms. The brief comparison does not justify changes to pooling, indexing or authentication. The latest database snapshot showed nine connections against the configured maximum of 100 and the same expense index and outbox sequential scan choices.

## Final technical verification — December 3, 2026

Verified application commit: `1ee2e33`.

| Verification | Result |
|---|---|
| Backend regression | 916 tests passed |
| Frontend regression | 119 tests passed |
| Alpine backend regression | 916 tests passed |
| Financial document OCR | 11 tests passed (backend subset) |
| Kubernetes synthetic load | 79 requests, zero failures |
| Main CI | Passed |
| Alpine verification | Passed |
| Secret security scan | Passed |

### Verification evidence

- [Main CI](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47190457860)
- [Alpine verification](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47190457923)
- [Secret security scan](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47190458058)

### Limitations

Historical performance measurements represent separate synthetic
workloads and are not production capacity guarantees.

The historical 10-user report records 303 requests, while a
separately retained CSV records 298 requests. Both recorded
zero failures. These results must not be treated as identical runs.

Kubernetes verification was performed in hosted CI using kind.
Production-scale load and long-duration reliability remain unverified.
