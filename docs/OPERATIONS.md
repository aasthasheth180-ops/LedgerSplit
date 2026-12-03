# LedgerSplit Deployment and Operations


---

# Engineering operations

Use the [container setup](OPERATIONS.md) for developer services and the [Kubernetes guide](../k8s/README.md) for the disposable environment. Use isolated synthetic data for drills and confirm the target context and namespace before executing any operational command.

| Operation | Runbook |
| --- | --- |
| Configure signals and inspect request, database and worker health | [Observability](OPERATIONS.md) |
| Diagnose startup, migrations, network and integration issues | [Troubleshooting](OPERATIONS.md) |
| Verify a backup in an isolated restore target | [Backup and recovery](OPERATIONS.md) |
| Exercise worker, dependency and rollout recovery | [Failure recovery](OPERATIONS.md) |
| Interpret Locust summaries, query plans and limits | [Performance](TESTING.md), [reliability checkpoint](TESTING.md) |
| Inspect delivery failures or replay safely | [Financial events](FINANCIAL_SYSTEM.md) |
| Review financial findings and opening provenance | [Financial reconciliation](FINANCIAL_SYSTEM.md) |

## Change verification

1. Confirm the branch, exact Git revision, dependencies and test target. Verify the server catalog name is `ledgersplit_test_db` before migrations or database tests. Resolve Redis using the Compose port and scope tests to logical DB 15 and unique keys.
2. Run focused regression checks first. Then run `python -m pytest -q -p no:cacheprovider` with real PostgreSQL, Redis, Kafka and the synthetic Tesseract fixture harness. Use the hosted workflow as the reproducible integration specification.
3. Validate tracked manifests with `python -m scripts.k8s_validate local ci monitoring`. Render and server-validate the disposable cluster before rollout. Wait for the migration and topic Jobs before deploying dependent workloads.
4. Run frontend `test`, `lint` and `build`. The browser workflow exercises same-origin routes against the built images and isolated data.
5. Inspect readiness, request/error/latency metrics, worker heartbeat, outbox lag, consumer failures and reconciliation findings. Review scan reports and restore evidence before approval. Preserve the failed gate when evidence is incomplete.

---

# LedgerSplit — Deployment Guide

## 1. Deployment Architecture

LedgerSplit uses a containerized full-stack architecture.

| Service | Responsibility |
|---|---|
| Frontend | React, TypeScript, Vite and Nginx |
| Backend | FastAPI REST API |
| Database | PostgreSQL 18 |
| Migrate | Alembic database migrations |
| Worker | Background payment reminders |

Nginx serves the frontend and proxies requests under `/api/` to the backend. PostgreSQL data is stored in the persistent `ledger_data` Docker volume.

## 2. Prerequisites

- Git
- Docker Desktop
- Docker Compose
- Available local port 8080

## 3. Clone the Repository

```powershell
git clone https://github.com/aasthasheth180-ops/LedgerSplit.git
cd LedgerSplit
```

## 4. Environment Configuration

Create a private `.env.docker` file containing the variables referenced by `docker-compose.yml`.

Configure the following application settings through the Compose environment:

| Variable | Purpose |
|---|---|
| APP_ENV | Application environment |
| DATABASE_URL | PostgreSQL connection string |
| POSTGRES_PASSWORD | Database password |
| JWT_SECRET_KEY | JWT signing secret |
| JWT_ALGORITHM | JWT signing algorithm; HS256 |
| ACCESS_TOKEN_EXPIRE_MINUTES | Access-token lifetime |
| TRUSTED_ORIGINS | Approved browser origins |
| GOOGLE_CLIENT_ID | Optional Google authentication client ID |

Generate a secure JWT secret using:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Keep all database credentials and JWT secrets outside version control.

The Google OAuth client ID is public configuration. Backend credentials must never be included in frontend build variables.

## 5. Start the Application

```powershell
docker compose --env-file .env.docker config --quiet
docker compose --env-file .env.docker up --build -d
```

Check service status:

```powershell
docker compose --env-file .env.docker ps
```

Open the application at:

http://localhost:8080

## 6. Database Migrations

The migration service automatically executes:

```bash
alembic upgrade head
```

PostgreSQL must become healthy before migrations execute. The backend starts after successful migration completion.

Check migration logs:

```powershell
docker compose --env-file .env.docker logs migrate
```

Inspect the current database revision:

```powershell
docker compose --env-file .env.docker exec backend alembic current
```

## 7. Deployment Verification

```powershell
curl.exe -i http://localhost:8080/api/health/live
curl.exe -i http://localhost:8080/api/health/ready
curl.exe -i http://localhost:8080/api/metrics
```

Expected results:

- Liveness: HTTP 200.
- Readiness: HTTP 200 when PostgreSQL is reachable.
- Metrics: HTTP 200 with request counts, latency and error rate.

## 8. Stop or Restart Services

Stop containers while preserving database storage:

```powershell
docker compose --env-file .env.docker down
```

Restart the application:

```powershell
docker compose --env-file .env.docker up -d
```

Do not use `docker compose down -v` unless permanent deletion of the local database is intended.

## 9. Production Deployment Requirements

Before public deployment:

- Configure APP_ENV as production.
- Use strong, securely managed credentials.
- Configure a production PostgreSQL instance.
- Enable HTTPS.
- Configure approved HTTPS origins.
- Verify secure authentication cookies.
- Restrict access to internal monitoring endpoints.
- Configure automated backups and recovery procedures.
- Configure external monitoring and alerts.
- Execute production smoke tests.

## 10. Current Deployment Status

Local containerized deployment has been implemented and verified.

Public hosting, production PostgreSQL infrastructure and public HTTPS verification remain pending.

---


# LedgerSplit — Backup and Recovery

## 1. Backup Strategy

LedgerSplit uses PostgreSQL custom-format backups through `pg_dump`.

Backups include database records, schemas, indexes, sequences, primary keys, foreign keys and uniqueness constraints.

## 2. Automated Backups

The reusable backup script is located at `scripts/backup.ps1`.

Run manually:

```powershell
.\scripts\backup.ps1
```

The script performs timestamped backup creation, archive readability validation, SHA256 checksum generation, retention cleanup and temporary container file removal.

## 3. Storage and Retention

Backups are stored outside the Git repository at:

`%LOCALAPPDATA%\LedgerSplit\backups`

- Retention period: seven days.
- Access: Windows account, SYSTEM and administrators.
- Schedule: daily at 3 AM.
- Scheduled task: LedgerSplitDailyBackup.
- Expired backup deletion: tested successfully.
- Scheduled execution: tested successfully.

Docker Desktop and the database container must be available for scheduled execution.

## 4. Recovery Procedure

Select the desired backup and verify its SHA256 checksum against the corresponding checksum file, where available.

Copy the backup into the database container:

```powershell
docker compose --env-file .env.docker cp "$backupFile" db:/tmp/recovery.dump
```

Create a separate recovery database:

```powershell
docker compose --env-file .env.docker exec -T db createdb -U ledger ledger_recovery
```

Stop if the database already exists or creation fails.

Restore the archive:

```powershell
docker compose --env-file .env.docker exec -T db pg_restore -U ledger -d ledger_recovery --exit-on-error --single-transaction /tmp/recovery.dump
```

Verify restored records before considering any production recovery or database replacement.

## 5. Recovery Test Results

Test date: November 28, 2026.

| Metric | Result |
|---|---|
| PostgreSQL version | 18.7 |
| Tables backed up | 13 |
| Initial backup size | 48,044 bytes |
| Archive entries | 121 |
| Initial measured restore duration | 1.709 seconds |
| Restoration errors | 0 |
| Initial core table fingerprint comparisons | 7/7 matched |
| Confirmed payment recovery | Passed |
| Retention deletion test | Passed |
| Scheduled backup execution | Passed |

The initial recovery test verified users, groups, group memberships, expenses, expense splits, payments and payment requests using record counts and content fingerprints.

A subsequent recovery test successfully restored a nonempty payment table containing one confirmed payment.

## 6. Financial Data Integrity

Recovery verification includes:

- User and group records.
- Group memberships.
- Expense records and splits.
- Payment records and confirmation status.
- Payment requests.
- Database constraints supporting referential integrity and idempotency.

## 7. Current Limitations

- Backups are stored locally and are not independently encrypted.
- Local backups do not protect against complete device loss.
- Recovery testing uses separate databases within the same PostgreSQL instance.
- Scheduled execution depends on local infrastructure availability.
- Measured restoration time reflects a small test dataset, not a production recovery-time guarantee.
- Point-in-time recovery and off-device encrypted backups remain future production improvements.

---

# LedgerSplit — Failure Recovery

## Objective

Validate application behavior during database unavailability, automatic database reconnection, and persistence of existing records.

## Test Environment

- Docker Compose
- FastAPI and SQLAlchemy
- PostgreSQL
- Isolated testing environment on localhost:8081
- Synthetic user and financial records
- Separate persistent database volume

## Scenario 1 — Database Disconnection

PostgreSQL was deliberately stopped while the backend remained running.

```powershell
docker compose -p ledgersplit-load --env-file .env.docker -f compose.yaml -f compose.load.yaml stop db
```

Observed behavior:

- Liveness endpoint returned HTTP 200.
- Readiness endpoint returned HTTP 503.
- Backend remained responsive.
- Readiness response reported database unavailability.

## Scenario 2 — Automatic Reconnection

PostgreSQL was restarted without restarting the backend.

```powershell
docker compose -p ledgersplit-load --env-file .env.docker -f compose.yaml -f compose.load.yaml start db
```

After a 10-second waiting period, both health endpoints returned HTTP 200.

SQLAlchemy connection pre-ping helps detect stale database connections and replace them when connectivity becomes available.

## Scenario 3 — Data Persistence

| Entity | Before Failure | After Recovery |
|---|---:|---:|
| Users | 332 | 332 |
| Groups | 222 | 222 |
| Expenses | 398 | 398 |
| Expense splits | 398 | 398 |
| Payments | 0 | 0 |

All inspected record counts remained unchanged.

## Financial Reliability Safeguards

LedgerSplit implements:

- Transaction rollback on failed database operations.
- Idempotency protection for financial submissions.
- Database locking for concurrent financial operations.
- Payment confirmation and rejection state validation.
- Protection against duplicate financial records.
- Persistent PostgreSQL storage.
- Database backup and restoration procedures.

Financial concurrency and transaction correctness are evaluated separately through automated regression tests.

## Recovery Procedure

1. Inspect container status and structured application logs.
2. Check backend liveness and database readiness.
3. Identify and resolve the database connectivity issue.
4. Restart PostgreSQL when necessary.
5. Verify that readiness returns HTTP 200.
6. Verify persisted records and financial consistency.
7. Investigate failed requests before retrying financial operations.

## Limitations

- This experiment simulated a controlled database shutdown, not an unexpected hardware failure.
- Matching record counts do not independently verify every stored field.
- The isolated database contained no payment records. Payment restoration was verified separately during backup recovery testing.
- Exact automatic reconnection time was not measured.
- In-flight financial writes during database failure were not tested in this experiment.
- Production failover, replication and automated incident alerting remain future improvements.

## Conclusion

The local application detected database unavailability, remained live during the outage, recovered database connectivity without a backend restart, and preserved the inspected database record counts.

---

# LedgerSplit — Observability and Monitoring

## 1. Overview

LedgerSplit implements local observability to monitor application health, performance, database connectivity, resource utilization, and request execution.

The monitoring architecture combines metrics, structured logging, distributed tracing, and alerting.

## 2. Technology Stack

| Technology | Responsibility |
|---|---|
| Prometheus | Metrics collection and alert evaluation |
| Grafana | Monitoring dashboards |
| OpenTelemetry | Request and database tracing |
| Jaeger | Trace visualization |
| SQLAlchemy | Database connection pool instrumentation |
| Docker Compose | Local monitoring infrastructure |
| Pytest | Automated observability testing |

## 3. Architecture

```text
Client
  |
  v
FastAPI Backend
  |
  +-- Structured JSON Logs
  |
  +-- Prometheus Metrics
  |       |
  |       v
  |   Prometheus
  |       |
  |       +-- Grafana Dashboard
  |       +-- Alert Rules
  |
  +-- OpenTelemetry
  |       |
  |       v
  |   Secure Trace Exporter
  |       |
  |       v
  |     Jaeger
  |
  +-- SQLAlchemy
          |
          v
      PostgreSQL
```

## 4. Application Metrics

- Total HTTP requests
- HTTP server errors
- Request processing duration
- Active requests
- Request throughput
- P50, P95 and P99 latency
- Requests grouped by HTTP method, route and status

Route templates and normalized HTTP methods are used to reduce metric label cardinality.

## 5. Database Monitoring

The application database pool is configured with:

- Pool size: 20
- Maximum overflow: 10
- Maximum connection capacity: 30
- Pool timeout: 30 seconds

Database metrics include pool capacity, checked-out connections, checked-in connections, overflow, utilization percentage and database readiness.

An independent short-lived database connection executes SELECT 1 to evaluate database availability without consuming the application connection pool.

## 6. Distributed Tracing

OpenTelemetry instruments HTTP requests and database query execution.

Jaeger provides visualization of request traces and database spans.

Request IDs and trace IDs support correlation between application logs and distributed traces.

A custom trace exporter restricts exported attributes and removes exception details, events and potentially sensitive span names.

Tracing is configurable through the OTEL_ENABLED environment variable.

## 7. Alerting Rules

| Alert | Condition | Duration |
|---|---|---|
| LedgerSplitAPIDown | Failed API scrape | 30 seconds |
| LedgerSplitHighErrorRate | Server error rate above 5% | 30 seconds |
| LedgerSplitHighLatency | P95 latency above 1 second | 30 seconds |
| LedgerSplitDatabasePoolHigh | Pool utilization above 80% | 30 seconds |
| LedgerSplitDatabasePoolCritical | Pool utilization at least 95% | 15 seconds |
| LedgerSplitDatabaseUnavailable | Database readiness equals zero | 15 seconds |

These thresholds are intended for local development and require production workload calibration.

## 8. Verified Failure Scenarios

| Scenario | Result |
|---|---|
| Backend unavailable | Alert firing verified |
| Backend restarted | Automatic alert recovery verified |
| Simulated HTTP 500 responses | Alert firing verified |
| Simulated slow responses | Alert firing verified |
| Database pool pressure | Warning and critical alerts verified |
| PostgreSQL service stopped | Database unavailable alert verified |
| PostgreSQL service restarted | Automatic alert recovery verified |

## 9. Automated Testing

Dedicated automated tests cover:

- Prometheus metrics
- HTTP metrics integration
- Database connection pool metrics
- Database tracing
- Sensitive trace data filtering
- HTTP tracing integration
- Request and trace correlation
- Optional tracing configuration
- Database readiness and recovery

All 25 dedicated tracing tests and six database readiness tests passed individually.

### Full Regression Test Results

- Total backend tests passed: 459
- Failed tests: 0
- Warnings: 2
- Execution time: 185.20 seconds
- Previous baseline: 395 passing tests
- Additional tests: 64
- Development database migration check: Passed
- Test database migration check: Passed
- Temporary simulation file: Removed
- PostgreSQL service recovery: Verified

### Known Technical Debt

- Pytest collection warning for the TestPayload model.
- Deprecated Starlette HTTP 422 status constant.

## 10. Running the Monitoring Stack

```powershell
docker compose -p ledgersplit-monitoring -f compose.monitoring.yaml up -d
```

Start the backend with tracing enabled:

```powershell
$env:OTEL_ENABLED="true"
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-access-log
```

Local monitoring interfaces:

- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000
- Jaeger: http://localhost:16686
- Prometheus alerts: http://localhost:9090/alerts

## 11. Limitations and Future Improvements

- Monitoring infrastructure is currently verified locally.
- External alert notification delivery is not implemented.
- Jaeger trace storage is not persistent.
- Alert thresholds require production calibration.
- Production metrics access requires appropriate network restrictions and authentication.
- Trace filtering reduces sensitive data exposure but does not guarantee complete protection.
- Database probe timeouts do not guarantee a strict overall scrape deadline.
- Sustained load testing and distributed failure testing remain future reliability tasks.

## 12. Engineering Outcome

The observability implementation provides visibility into application health, HTTP performance, database resource utilization and request execution.

Controlled failure simulations demonstrate that the monitoring system can detect several application and database failure conditions, supporting faster diagnosis and recovery.

---

# LedgerSplit — Monitoring and Troubleshooting

## 1. Monitoring Overview

LedgerSplit implements:

- Structured backend request logging.
- Unique request identifiers.
- Liveness and readiness endpoints.
- API request counters.
- Mean request latency.
- Server error counts and error rates.
- Generic responses for unexpected server errors.

## 2. Health Endpoints

| Endpoint | Purpose |
|---|---|
| `/api/health/live` | Verify application availability |
| `/api/health/ready` | Verify database connectivity |
| `/api/metrics` | Inspect application request metrics |

```powershell
curl.exe -i http://localhost:8080/api/health/live
curl.exe -i http://localhost:8080/api/health/ready
curl.exe -i http://localhost:8080/api/metrics
```

A readiness failure indicates that the application cannot successfully complete its database connectivity check.

## 3. Structured Logging

Inspect recent backend logs:

```powershell
docker compose --env-file .env.docker logs --tail=50 backend
```

Example structured log:

```json
{
  "request_id": "c0a014e6140b4713a9a95dbff81fd467",
  "method": "GET",
  "status": 401,
  "duration_ms": 416.23
}
```

The `X-Request-ID` response header can be matched against backend logs to investigate individual requests.

Application request logs intentionally exclude request bodies, authentication tokens and passwords.

Avoid sharing unredacted infrastructure logs or environment configuration.

## 4. Verified Local Monitoring Results

Observed on November 28, 2026:

| Metric | Observed value |
|---|---:|
| Total requests | 46 |
| Server errors | 0 |
| Mean latency | 8.48 ms |
| Error rate | 0.0% |

These values represent a local runtime observation, not a controlled performance benchmark.

## 5. Common Failures

### Backend Unavailable

```powershell
docker compose --env-file .env.docker ps
docker compose --env-file .env.docker logs --tail=50 backend
```

Check backend startup, configuration and database availability.

### Database Connection Failure

```powershell
docker compose --env-file .env.docker logs --tail=50 db
docker compose --env-file .env.docker exec db pg_isready -U ledger -d ledger
```

Verify database credentials, connection configuration and container health.

### Migration Failure

```powershell
docker compose --env-file .env.docker logs migrate
```

Investigate the migration error before restarting the application. Back up existing data before attempting destructive schema changes.

### Authentication Failure

HTTP 401 indicates missing, invalid, expired or otherwise rejected authentication credentials.

Check the session state and attempt authentication again.

HTTP 403 indicates that access was forbidden. Verify group membership, ownership, permissions and trusted-origin configuration.

### Google Sign-In Unavailable

Verify:

- Google client ID configuration.
- Authorized JavaScript origins.
- Matching frontend and backend client IDs.

Rebuild the frontend after changing build-time Google configuration.

### Frontend or API Routing Failure

```powershell
docker compose --env-file .env.docker logs --tail=50 frontend
```

Check Nginx configuration, backend health and `/api/` routing.

### Reminder Worker Failure

```powershell
docker compose --env-file .env.docker logs --tail=50 worker
docker compose --env-file .env.docker restart worker
```

Verify database availability and worker status. A running worker alone does not prove successful reminder delivery.

### Duplicate or Conflicting Financial Requests

HTTP 409 may indicate an idempotency conflict, incompatible financial state or another business-rule conflict.

Refresh the current ledger state before submitting another operation. Do not blindly retry financial requests with new idempotency keys.

## 6. Proposed Monitoring Alerts

The following are initial operational thresholds for future external monitoring:

| Condition | Proposed alert |
|---|---|
| Readiness failure | Three consecutive failed checks |
| Server error rate | Above 5% over five minutes |
| API latency | Mean above 500 ms over five minutes |
| Worker unavailable | Worker process stops unexpectedly |

These thresholds are proposed, not currently automated or validated through load testing.

## 7. Monitoring Limitations

- Metrics are stored in process memory.
- Metrics reset when the backend restarts.
- Metrics are not aggregated across multiple backend processes.
- Health-check traffic contributes to request metrics.
- Readiness verifies database connectivity, not complete schema correctness.
- External monitoring dashboards and automated alerts are not yet configured.

## 8. Incident Investigation

1. Identify the failing operation.
2. Capture the HTTP status and request ID.
3. Inspect the corresponding backend logs.
4. Verify container and database health.
5. Investigate the underlying failure.
6. Apply the appropriate correction.
7. Repeat health checks and verify the affected workflow.

Preserve financial records and database volumes during troubleshooting.

---

# Local container smoke test
Run `docker compose --env-file .env.docker up --build -d` and `docker compose --env-file .env.docker ps -a`.
Open http://localhost:8080. Readiness: /api/health/ready. Metrics: /api/metrics.
The local stack uses development mode and HTTP; production requires HTTPS, a random JWT secret, HTTPS trusted origins, secure cookies and a private database. Do not expose metrics publicly in production. Configure Google OAuth client ID and authorized origin separately. Logs omit request bodies and tokens; metrics are per process and reset on restart. Use `docker compose --env-file .env.docker logs --tail=100 backend worker migrate` for diagnosis. Stop with `docker compose --env-file .env.docker down` (do not add -v unless intentionally deleting container data).
