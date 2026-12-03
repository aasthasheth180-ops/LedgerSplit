# LedgerSplit Kubernetes Deployment

## Environments

- Local: isolated development and integration environment.
- CI: disposable Kubernetes integration environment.

Neither environment is intended for production deployment.

## Configuration

Non-sensitive configuration is stored in the base ConfigMap.
Environment-specific settings are managed through Kustomize overlays.

## Secrets

The application expects a Kubernetes Secret named
`ledgersplit-secrets`.

Required keys:

- POSTGRES_PASSWORD
- DATABASE_URL
- JWT_SECRET_KEY
- LEDGERSPLIT_PROXY_TOKEN

Actual credentials must never be committed to Git.

Local credentials will be generated separately.
CI credentials will be generated for each isolated test environment.

Do not reuse existing development or production database credentials.

## Validation

Render the base configuration without starting a cluster:

    kubectl kustomize k8s/base

Run `python -m scripts.k8s_validate local ci monitoring` to check rendered
references, resource bounds, probes and deployment gates offline.

After owner approval and a resource check, use a dedicated local context with
a policy-enforcing CNI. The reduced local overlay uses isolated in-cluster
dependencies. Verify free host RAM and current container usage before startup.
The workflow uses a disposable hosted runner with Calico.

Any future deployment outside these disposable CI runs requires explicit
owner approval for the exact Git SHA, image digests and target environment.
Review the regression and scan results, migration compatibility and rollback
procedure before requesting that approval. The current workflow builds and
tests images and has no production release step.

Build both app images with the same full Git SHA tag and load them into the
selected cluster. Generate synthetic Secrets once with
`python -m scripts.generate_k8s_secrets --environment local`.
Then run
`python -m scripts.k8s_deploy --profile local --context kind-ledgersplit-local --image-tag <SHA> --secret-file k8s/overlays/local/secrets.env`.
Run one deployment command at a time. The command applies configuration,
creates the Secret if absent, waits for dependencies, runs each prerequisite
Job, and rolls out the application after both Jobs succeed. Retry after
diagnosing the failed gate. Use a forward-compatible migration policy for
application rollback. Retain PVCs and the existing Secret on a restart.

For local access forward the frontend Service over loopback. The optional
monitoring overlay adds per-Pod Prometheus discovery and keeps the endpoint
internal. The hosted observability harness provisions the existing Grafana
dashboard and Prometheus alert rules, sends sanitized API traces to Jaeger,
and scrapes all five worker heartbeat metrics. Use `max` across Pod series
for identical database-wide gauges and sum process-local counters where
appropriate. Grafana's anonymous Viewer is confined to a loopback port
forward in the disposable namespace. The overlay contains no public UI
Service. Apply the assets through the hosted harness so it can assemble
the existing monitoring files and verify health, traces and alert recovery.

The shared proxy token is scoped to the frontend and backend containers.
The local connection uses in-cluster HTTP. Cluster administrators, nodes
and principals with permission to create or relabel Pods or read Secrets
must be trusted. The current policies constrain ingress. Egress stays open
for DNS, configured identity and email integrations and Kubernetes API
discovery while egress validation remains pending. Keep this profile
isolated, with synthetic data.

## Runtime verification

Pending:

- Database migrations
- Application readiness
- Worker heartbeat probes
- Graceful shutdown
- Persistent storage
- Network isolation
- Financial concurrency and recovery
- Deployment rollout and rollback

See the [security remediation checkpoint](../docs/SECURITY_REMEDIATION.md) for workload-specific writable paths, scan evidence and the status of hosted runtime re-verification.
