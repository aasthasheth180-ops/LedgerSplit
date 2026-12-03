# Engineering operations

Use the [container setup](container-setup.md) for developer services and the [Kubernetes guide](../k8s/README.md) for the disposable environment. Use isolated synthetic data for drills and confirm the target context and namespace before executing any operational command.

| Operation | Runbook |
| --- | --- |
| Configure signals and inspect request, database and worker health | [Observability](OBSERVABILITY.md) |
| Diagnose startup, migrations, network and integration issues | [Troubleshooting](TROUBLESHOOTING.md) |
| Verify a backup in an isolated restore target | [Backup and recovery](BACKUP_RECOVERY.md) |
| Exercise worker, dependency and rollout recovery | [Failure recovery](FAILURE_RECOVERY.md) |
| Interpret Locust summaries, query plans and limits | [Performance](PERFORMANCE.md), [reliability checkpoint](RELIABILITY_CHECKPOINT.md) |
| Inspect delivery failures or replay safely | [Financial events](FINANCIAL_EVENTS.md) |
| Review financial findings and opening provenance | [Financial reconciliation](FINANCIAL_RECONCILIATION.md) |

## Change verification

1. Confirm the branch, exact Git revision, dependencies and test target. Verify the server catalog name is `ledgersplit_test_db` before migrations or database tests. Resolve Redis using the Compose port and scope tests to logical DB 15 and unique keys.
2. Run focused regression checks first. Then run `python -m pytest -q -p no:cacheprovider` with real PostgreSQL, Redis, Kafka and the synthetic Tesseract fixture harness. Use the hosted workflow as the reproducible integration specification.
3. Validate tracked manifests with `python -m scripts.k8s_validate local ci monitoring`. Render and server-validate the disposable cluster before rollout. Wait for the migration and topic Jobs before deploying dependent workloads.
4. Run frontend `test`, `lint` and `build`. The browser workflow exercises same-origin routes against the built images and isolated data.
5. Inspect readiness, request/error/latency metrics, worker heartbeat, outbox lag, consumer failures and reconciliation findings. Review scan reports and restore evidence before approval. Preserve the failed gate when evidence is incomplete.
