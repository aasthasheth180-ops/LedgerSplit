# Engineering implementation log

## Kubernetes and CI

- `app/core/trusted_proxy.py`, `app/main.py`, `k8s/base/frontend.yaml`, the Nginx template and the secret generator establish the proxy boundary. Nginx supplies a single client identity and an internal token. Uvicorn delegates proxy interpretation to the application. Direct business requests require the token. The public proxy blocks metrics. Pod identities can change without configuration changes.
- `k8s/overlays`, `scripts/k8s_deploy.py` and `scripts/k8s_validate.py` define local and disposable CI configurations. Dependency workloads roll out before migration and topic initialization, then applications roll out. Each attempt creates fresh Jobs so immutable Job specs are safe. Run one deployment at a time per namespace. The current active Job guard does not atomically serialize concurrent deploy commands.
- The optional monitoring overlay uses namespace-scoped RBAC and Prometheus Pod discovery. A Pod's process counters belong to that Pod. Database-wide gauges should be deduplicated across Pod series. Grafana, Jaeger and per-worker Prometheus export remain open Kubernetes tasks.
- `.github/workflows/ci.yml` and `scripts/k8s_smoke.py` define real-service regression, image checks, server-side validation and disposable kind smoke tests. Calico is configured for policy enforcement. The smoke checks include negative connectivity and persistence across a database restart. The workflow requires verification on an approved published checkpoint.

## Product and reliability

- `app/services/group_service.py` and `tests/test_group_edit_checkpoint.py` restore the locked group lookup in the update transaction and check owner and nonowner behavior.
- `frontend/src/pages/FinancialAuditPage.tsx`, its component test, the router and sidebar provide an owner report UI. The server remains responsible for access control. Group changes cancel outstanding requests.
- `scripts/locust_summary.py` and its tests validate and report the aggregate request count, error rate, throughput and latency percentiles. The historical performance reports are preserved. See [the reliability checkpoint](RELIABILITY_CHECKPOINT.md).

## Verification commands

- `python -m scripts.k8s_validate local ci monitoring` rendered and statically checked 32 local, 32 CI and 38 local-plus-monitoring objects. It did not contact a cluster.
- `python -m pytest -p no:cacheprovider --basetemp <fresh-workspace-path> -q --tb=short tests/test_trusted_proxy.py tests/test_group_edit_checkpoint.py tests/test_k8s_secrets.py tests/test_worker_health.py tests/test_worker_lifecycle.py tests/test_config.py tests/test_locust_summary.py tests/test_k8s_deploy.py` passed 111 focused tests with zero skips and zero failures. The unique temporary path resolved a Windows access error. The deploy gate tests mock kubectl.
- `npm.cmd --prefix frontend run test` passed 119 tests. `npm.cmd --prefix frontend run lint` passed with four warnings in unchanged files. `npm.cmd --prefix frontend run build` passed TypeScript and Vite.
- `docker compose --env-file .env.docker config --quiet` passed for base, base plus Kafka, base plus load and the standalone monitoring file. Docker reported that the sandbox could not read its user config.

## Design discussion

- **How can an API trust a dynamic proxy?** Authenticate the proxy assertion independently of ephemeral Pod IPs, have the proxy overwrite user-provided headers, and restrict access to the backend through network policy.
- **Why use an explicit migration barrier?** Kubernetes reconciles workloads concurrently. A manifest's position in a file supplies no startup dependency. A completed Job provides an observable prerequisite.
- **Why do p95 and p99 matter?** A mean can mask slow requests under pool contention. Compare percentiles with the same workload and report request errors alongside latency.

These records describe AI-assisted changes in the workspace.

## Pre-publication audit

- Compared the tracked diff and untracked path inventory, including the inherited Phase 8 work, against the [publication plan](GIT_PUBLICATION_PLAN.md). Checked for test deletions and reviewed the only edited baseline test file. Reviewed the two workflow triggers, their read-only permissions and full action SHAs.
- Added `**/secrets.env` to `.dockerignore` so backend Docker builds exclude generated Kubernetes credentials from their build context. The existing Dockerfile copies selected directories and files. The audit found a context exposure path without observing a leaked image or log.
- Added timeout and ref-based cancellation to the existing secret scan workflow. Corrected the progress wording to distinguish the ASGI proxy tests from live Nginx verification.
- Repeated the 111 focused backend tests and 119 frontend tests. Repeated the offline Kustomize, Compose and whitespace checks. Ran `python -m alembic heads` and observed one head. No database connection was needed for that command.

## Hosted corrective work

- Added a checked Gitleaks download digest from its official release. Required dependency, image and manifest scans retain failing exit codes.
- Made the Google and Redis configuration tests self-contained after the first service-backed run found environment-dependent failures. The test assertions remain unchanged.
- Added real proxy rate-limit, failed migration, isolated restore and Redis/Kafka outage checks to the disposable smoke harness. Added a hosted Locust baseline stage.
- Added `scripts/k8s_monitoring.py`, the monitoring overlay and a label-free worker heartbeat gauge. The overlay supplies an existing Grafana dashboard and a Jaeger OTLP path. Verification checks two API targets, five worker targets, dashboard provisioning and exported traces. Its UI access is through loopback port forwarding.
- Verified 182 local focused tests and statically validated 46 monitoring-profile objects. Hosted results for the additions remain pending.
- Hosted run 47036221789 verified 916 backend tests, five browser journeys, backend and worker scrape targets, Grafana and Jaeger. It also captured the first Locust baseline and verified a restored synthetic group. The failing two-event outbox assertion was corrected for the next run.
- Resolved and pinned public OCI manifest digests with `docker buildx imagetools inspect IMAGE`. No local daemon workload started. Added read-only roots to the API, workers, gate jobs and Prometheus, with bounded writable worker scratch volumes. The next hosted run exercises these settings.
- The fourth image scan reported older Python library copies alongside the updated application dependencies. Removed the unused runtime installer and its bundled wheel after the install step. The hosted OCR fixture checks that `pip` is absent in the final image. The image scan still runs against the full runtime image.
- Hosted run 47040327435 then passed the 916-test backend, 119-test frontend and five-test browser regressions, plus the complete synthetic cluster recovery and monitoring scenario. Frontend and Python image packages cleared the high and critical image thresholds. The backend OS and supporting workload manifest findings kept the workflow red. See the current [acceptance tracker](../PROGRESS.md).

## 2026-12-03 — Security and documentation checkpoints

- Reviewed the published baseline and preserved existing working-tree evidence. Added six read-only workload roots, bounded runtime volumes and a static root policy check. Scoped the two ordinary settings to the backend container. CI keeps the high and critical gates and now saves JSON reports and image sizes. Its synthetic OCR container has a read-only root and explicit scratch.
- Verified `python -m scripts.k8s_validate local ci monitoring` (32, 32 and 46 objects), all four `docker compose ... config --quiet` variants, and 10 focused pytest cases for trusted proxy and document features (7 deselected). These selected checks used no database fixtures or real OCR process.
- Ran `npm.cmd --prefix frontend run test` (119 passed), `npm.cmd --prefix frontend run lint` (four existing warnings), and `npm.cmd --prefix frontend run build` (TypeScript and Vite passed). Checked the 55 business API operations against FastAPI OpenAPI and validated documentation links. Standalone Trivy 0.69.3 passed `trivy config --severity HIGH,CRITICAL --exit-code 1 k8s` with zero findings across 14 files. One unrelated AWS CloudFront rule required a newer Trivy version. Full changed-runtime integration, container scans, and database migration checks remain pending hosted verification.
- Added the root README, architecture and ERD, API and operations references, and threat model. Separate learning materials were subsequently removed at the owner's request.