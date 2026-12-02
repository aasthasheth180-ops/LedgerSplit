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