# LedgerSplit Engineering Decisions


---

# Engineering Incident Journal

Record meaningful incidents as they arise. Use the sections below for each entry. Separate measurements, hypotheses, and confirmed causes. Update the entry when new evidence changes the diagnosis. Use synthetic data and redact credentials, personal information, and financial records.

## Incident 001 — Insufficient sustained memory for local Kubernetes

**Recorded** 2026-12-02

**Status** Kubernetes startup paused at preflight. The cluster was never started.

### 1. Problem and symptoms

Phase 8 calls for a single-node Docker Desktop kind cluster alongside isolated Compose dependencies. On a laptop with about 16 GB of installed RAM, Windows was already under pressure. The owner reported roughly 90% memory use, 1.6 GB available, and 1.35 GB attributed to VmmemWSL in Task Manager. Those were owner observations at a different time from the terminal samples.

### 2. Relevant messages

Docker Desktop reported `State: disabled`, `Mode: kind`, `Node Count: 1`, `Progress Message: Kubernetes is stopped`, and `Error: None`. There was no Kubernetes startup error, pod eviction, or out-of-memory event to diagnose. An earlier sandboxed Windows CIM query returned `Access denied`. An approved read-only rerun obtained the memory measurements.

### 3. Concepts involved

- **Host and guest memory.** Windows, the WSL 2 Linux VM, and containers report memory at different layers. Container statistics do not capture every allocation in the VM or on the host. Summing container readings cannot predict exactly how much Windows will reclaim.
- **Working sets, page cache, and reclamation.** Kernels use memory for running processes and cached file data. Stopping a process may release pages inside the guest before the host reports more capacity. Concurrent allocations elsewhere can also change the host reading. WSL has configurable memory-reclaim behavior. The corresponding settings were not inspected for this incident. [Microsoft WSL configuration reference](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)
- **Scheduling and enforcement.** Kubernetes uses resource requests when deciding whether a pod fits. Memory limits constrain containers at runtime and can lead to an OOM kill. Node allocatable memory and Windows headroom answer different questions. A single node still runs the control plane and system workloads alongside the application. [Kubernetes resource management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- **Capacity versus persistence.** Stopping a container releases its running workload. Named volumes persist independently, so memory preflight does not require deleting stored data.

### 4. Initial hypotheses

1. Existing LedgerSplit containers contributed enough to pressure that stopping them might leave room for the reduced profile.
2. WSL guest memory or cache could be reclaimed gradually, so one immediate reading might understate the recovered headroom.
3. Host activity or other allocations could consume the initial gain. A sequence of host readings would help distinguish a stable improvement from a temporary one.

### 5. Investigation procedure

1. Measure Windows available physical memory and record Docker’s Linux VM capacity.
2. Sample running containers to identify the largest LedgerSplit workloads. Confirm Kubernetes is disabled before measuring.
3. Stop only running containers in the three explicitly authorized LedgerSplit Compose projects. Leave containers, configuration, and volumes in place.
4. Sample Windows memory four times at five-second intervals, then take a later spot reading. Verify the cluster state, existing data volumes, and Git index.

### 6. Commands and arguments

| Command | Purpose and arguments |
| --- | --- |
| `Get-CimInstance Win32_OperatingSystem` | Reads operating-system counters. `FreePhysicalMemory` is reported in KiB, so dividing by 1024 gives MiB. |
| `docker info --format '{{.NCPU}} {{.MemTotal}} {{.OSType}}'` | Prints only Docker-visible CPUs, memory in bytes, and OS type. `--format` avoids a broad engine information dump. |
| `docker stats --no-stream --format '{{.Name}} {{.MemUsage}}'` | Takes one sample and prints container names, usage, and the displayed limit. |
| `docker desktop kubernetes status` | Reads the Desktop-managed cluster status and provisioner. |
| `docker ps -q --filter "label=com.docker.compose.project=$project"` | Selects only running container IDs for a specified Compose project. `-q` prints IDs for passing to the next command. |
| `docker stop @ids` | Passes the selected IDs as separate PowerShell arguments and stops those containers. The audit used `ledgersplit-load`, `ledgersplit-monitoring`, and `ledgersplit` as project filters. |
| `Start-Sleep -Seconds 5` | Adds five seconds between host samples to observe short-term reclamation and fluctuations. |
| `docker volume ls --format '{{.Name}}' --filter label=com.docker.compose.project=ledgersplit` | Lists only volume names belonging to the base project. |
| `git --no-optional-locks status --short --branch` and `git diff --cached --name-only` | Check the branch, existing workspace changes, and staged paths. The preflight did not stage any files. |

### 7. Root cause and confidence

**Verified blocker:** Windows did not have sustained available RAM for the planned local stack. The laptop had **947 MiB** available just before stopping the services. The four post-stop readings were **1,266, 1,271, 1,231, and 1,175 MiB**. A later reading fell to **764 MiB** while Kubernetes remained disabled. Before shutdown, the Kafka container alone used about **506 MiB**. Docker reported about **7.42 GiB** of VM capacity, which is a separate measure from currently available Windows RAM.

A subsequent read-only sample reported 2,492 MiB available out of 15,690 MiB visible to Windows. That single sample does not establish sustained headroom. No cluster startup was attempted.

**Unconfirmed underlying cause:** The investigation did not attribute the final decline to a specific process, WSL cache, or a memory leak. No cluster was started, so no measurement establishes the cluster’s actual startup peak. The **2.5–3 GiB** headroom figure is a planning estimate for a reduced-profile trial, subject to actual startup measurements.

### 8. Alternatives and tradeoffs

- **Run the environments sequentially.** This removes workload overlap and preserves data, but the observed stop did not free enough sustained memory by itself.
- **Reduce the first startup profile.** Single replicas and deferred optional monitoring lower initial demand. The required dependencies and control plane still consume memory. Aggressive limits can cause restarts instead of saving a successful run.
- **Run dependencies inside Kubernetes.** This can simplify networking, at the cost of adding storage and recovery work. It does not remove the dependency workloads from the laptop.
- **Change Docker Desktop or WSL memory settings.** A different cap or reclaim policy could change memory behavior, but configuration changes affect the runtime and may require a restart. Those changes need separate approval and measurements.

### 9. Selected response

Pause cluster startup under the owner’s memory condition. Leave the authorized LedgerSplit services stopped for the preflight and use fresh measurements before attempting the reduced profile. This protects the existing data and avoids turning a capacity warning into an uncontrolled restart or paging experiment.

### 10. Code and configuration changes

The intervention changed only the running state of the selected LedgerSplit containers. It did not change application code, Compose configuration, Docker Desktop resource allocation, or WSL settings. This journal records the incident.

### 11. Verification

- Repeated host readings confirmed that the initial increase was temporary.
- Docker Desktop still reported Kubernetes disabled.
- The PostgreSQL, Redis, and Kafka named volumes were present after the stop.
- The Git index was empty and the pre-existing workspace changes were preserved.
- Kubernetes startup, rollout, and application recovery were outside this preflight and remain unverified.

### 12. Prevention

Measure host headroom over several samples before starting a new environment. Budget for startup spikes as well as steady usage, and schedule image builds, monitoring, and replica scaling separately on constrained laptops. Record host RAM, Docker capacity, container usage, and eventually Kubernetes node allocatable memory as separate readings. Use scoped stop commands for a pause and keep data recovery separate from resource management.

### 13. Beginner-friendly explanation

Docker runs the Linux services inside a VM on Windows. Kubernetes adds more programs there to schedule and supervise the services. The memory numbers come from different layers, so closing the containers can reduce Linux’s workload without immediately giving the same amount of memory back to Windows. We checked several times. The available space briefly rose, then dropped again, so we paused before adding more load.

### 14. Interview questions and answers

**How do Kubernetes memory requests and limits differ?** A request informs scheduling. A limit constrains runtime memory use. A pod can fit by its request and still encounter memory pressure when it starts doing work.

**What is the difference between an OOM kill and an eviction?** An OOM kill terminates a process when the kernel cannot satisfy an allocation under a memory constraint. An eviction is a kubelet action to remove a pod, for example when the node is under resource pressure. In this incident, neither occurred.

**Why might Docker report less usage while Windows availability improves only briefly?** Container accounting covers one layer. VM-level caches, kernel use, reclaim timing, and other host allocations also affect the Windows measurement. Comparing several timestamped samples helps avoid attributing a change without evidence.

**Why stop containers instead of deleting volumes during a capacity investigation?** The workload’s memory and the volume’s persisted data serve different purposes. Stopping isolates the running workload’s effect while preserving the ability to restart and recover.

### 15. Independent exercise

Take six read-only samples, five seconds apart, with the system in its current state. Record Docker capacity separately and list the top two LedgerSplit containers if any are running. Compare the minimum and maximum host readings. Write one sentence describing what the measurements establish and one sentence naming something they cannot establish. This exercise requires no startup, shutdown, or configuration change.

```powershell
1..6 | ForEach-Object {
    $memoryKiB = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory
    [pscustomobject]@{
        Time = Get-Date -Format 'HH:mm:ss'
        AvailableMiB = [math]::Round($memoryKiB / 1024)
    }
    if ($_ -lt 6) { Start-Sleep -Seconds 5 }
}
docker info --format '{{.MemTotal}}'
docker stats --no-stream --format '{{.Name}} {{.MemUsage}}'
```

## Incident 2 — Windows pytest temporary directory denied

1. **Problem.** Focused backend tests reached the first temporary-file fixture and stopped during setup.
2. **Error.** `PermissionError: [WinError 5] Access is denied` while scanning pytest's per-user temporary root. Pytest also warned about creating its cache.
3. **Concepts.** Filesystem access controls, sandbox boundaries, test fixture setup and test report provenance.
4. **Hypotheses.** The secret generator could have rejected input, or pytest could have lacked permission to create its fixture.
5. **Investigation.** Reran with first-error output and followed the traceback to `os.scandir` during `tmp_path` setup.
6. **Commands.** `python -m pytest -q -x --tb=short ...` stops at the first failed setup and shortens the traceback. The retry used `-p no:cacheprovider` and `--basetemp` with a fresh GUID-derived path under the workspace virtual environment.
7. **Verified cause.** Pytest could not enumerate its default temporary root under the execution permissions. The test body never ran.
8. **Alternatives.** A dedicated writable workspace path isolates fixtures. Changing Windows permissions would affect a wider area.
9. **Selected solution.** Used a fresh workspace path with the approved execution permissions.
10. **Changes.** Only the invocation changed. Test fixtures and product code were preserved.
11. **Verification.** The original focused list passed all 103 tests after the retry.
12. **Prevention.** Use fresh, verified workspace paths for test fixtures. Pytest may replace an explicitly supplied existing base directory.
13. **Beginner explanation.** The test runner could not set up its scratch space, so it never reached the code it was supposed to test.
14. **Interview Q&A.** How do you spot a fixture failure? Look for errors during setup and the last system call in the traceback.
15. **Exercise.** Run a small pytest test using `tmp_path` twice with distinct fresh base directories and inspect the generated paths.

## Incident 3 — Group update read before assignment

1. **Problem.** Source review found an unconditional read of the local `group` variable in the group update path.
2. **Error.** The pre-fix source would raise `UnboundLocalError` on that path. No live HTTP failure was captured.
3. **Concepts.** Definite assignment, transaction locking, authorization and rollback.
4. **Hypotheses.** The existing code may have dropped a lookup or moved it below the first read.
5. **Investigation.** Traced group update from the route through membership authorization and compared it with the existing group locking helper.
6. **Commands.** `rg -n 'update_group|lock_group' app` locates the related symbols and shows line numbers. The focused pytest command runs the group edit regression alongside proxy tests.
7. **Verified cause.** The local variable was read before the update service assigned it. History would be needed to identify when the lookup disappeared.
8. **Alternatives.** An unlocked read would supply the object but leave a gap between checking and writing. Reusing the row lock keeps the read within the transaction.
9. **Selected solution.** Load through `lock_group` before reading group state and performing the owner check.
10. **Changes.** Updated `app/services/group_service.py` and added `tests/test_group_edit_checkpoint.py`.
11. **Verification.** Focused owner-success and nonowner-rollback assertions passed. Live browser verification remains pending.
12. **Prevention.** Keep strict undefined-name checks and cover entry points for both allowed and denied mutations.
13. **Beginner explanation.** Before changing a group, the program must fetch it, reserve the row for the transaction, and check who is making the request.
14. **Interview Q&A.** Why lock before checking? The same transaction can validate and mutate a stable row while competing writers wait.
15. **Exercise.** In an isolated fixture, compare simultaneous updates with and without a row lock and observe which transaction waits.

## Incident 4 — Frontend matcher unavailable

1. **Problem.** The new Financial History test located its content and then failed its assertion.
2. **Error.** `Error: Invalid Chai property: toBeVisible`.
3. **Concepts.** Test framework extension, dependency configuration and DOM assertions.
4. **Hypotheses.** The element could have been missing, or the matcher could have been unavailable.
5. **Investigation.** Checked the reported expression and the assertion patterns in the existing frontend tests.
6. **Commands.** `npm.cmd --prefix frontend run test` runs the existing Vitest script with the frontend package as its working project.
7. **Verified cause.** The matcher was unavailable in the configured runner. The DOM query had returned an element.
8. **Alternatives.** Add a project-wide matcher extension or use the existing runner's supported assertions.
9. **Selected solution.** Assert that the queried DOM elements are present with the built-in matcher.
10. **Changes.** Updated assertions in `FinancialAuditPage.test.tsx`; no product or dependency changes were needed.
11. **Verification.** The final full frontend run passed all 119 tests.
12. **Prevention.** Check the repository's test setup before using optional matchers.
13. **Beginner explanation.** The test runner understood how to find the element but did not recognize the particular assertion method.
14. **Interview Q&A.** How do you distinguish a test setup failure from a product failure? Trace which expression failed and identify whether the runner reached the product assertion.
15. **Exercise.** Use the existing runner to assert an accessible option appears after selection, then change its label temporarily in the test fixture to see the query fail.

## Incident 5 — Generated Kubernetes credentials could enter a Docker build context

1. **Problem.** The pre-publication review found a path from a local generated file to the backend Docker build context.
2. **Error.** No build error or disclosure was observed. This was a source-level finding.
3. **Concepts.** Build context, secret management, least privilege and defense in depth.
4. **Hypotheses.** The file could be excluded by Git, by Docker, or by both.
5. **Investigation.** Compared the generator's output name with the Git exclusions, the Docker context rules and the backend Dockerfile's selective copies.
6. **Commands.** `git check-ignore k8s/overlays/local/secrets.env` checks Git's path rules. `Get-Content .dockerignore` checks rules for build context packaging.
7. **Verified cause.** The generated name matched the Git rules and fell outside the existing Docker rules. A generated file could therefore be available to a build context.
8. **Alternatives.** Generate secrets outside the context, narrow the build context or exclude the exact generated filename.
9. **Selected solution.** Exclude the generated filename at any depth while retaining the public example.
10. **Changes.** Added `**/secrets.env` to `.dockerignore`.
11. **Verification.** Reviewed the filename and rule statically. An image build was deferred under the local resource constraint.
12. **Prevention.** Review both Git and build-context rules when adding secret-generation paths.
13. **Beginner explanation.** Git and Docker package files for different purposes. Each has its own exclusion list.
14. **Interview Q&A.** Can a file be outside Git but inside a Docker build context? Yes. The tools select their input independently.
15. **Exercise.** Compare Git and Docker ignore rules for a fictitious credential filename on paper and name where each rule takes effect.

## Incident 6 — First hosted regression stopped before test execution

1. **Problem.** The backend job stopped during static analysis after installing dependencies.
2. **Error.** Ruff reported ten F821 undefined names, including `Session` and `InvalidRefreshTokenError`.
3. **Concepts.** Static name analysis, test collection, dead code and gated CI.
4. **Hypotheses.** The file could have missing imports in a live test, or contain a function copied from the application.
5. **Investigation.** Inspected hosted job steps and traced all diagnostics to one unreferenced function below the tests.
6. **Commands.** `ruff check --select E9,F63,F7,F821 app scripts tests` checks syntax and unresolved names across all three trees. `pytest --collect-only -q tests/test_session_service.py` inventories tests without running fixtures.
7. **Verified cause.** The unreferenced function used names absent from the test module and pytest did not collect it as a test.
8. **Alternatives.** Supply its missing imports or remove the unused duplicate.
9. **Selected solution.** Removed the unused function and retained the service, all assertions and the other refresh coverage.
10. **Changes.** `tests/test_session_service.py`.
11. **Verification.** Six tests still collect from the file. Hosted service-backed execution is pending.
12. **Prevention.** Run the same static checks before publication.
13. **Beginner explanation.** Test discovery can ignore a function even though a lint tool still checks its code.
14. **Interview Q&A.** Why use both lint and tests? Tests exercise chosen paths. Static checks can detect defects in code tests never call.
15. **Exercise.** Create an uncalled function with an undefined variable in a scratch project and compare pytest collection and Ruff output.

## Incident 7 — Container scan found operating-system and Python advisories

1. **Problem.** The first backend image scan failed before kind startup.
2. **Error.** Trivy reported 84 high or critical OS findings and seven high Python findings.
3. **Concepts.** Transitive dependencies, distro security updates, fixed-version metadata and CI failure isolation.
4. **Hypotheses.** The release could contain vulnerable applications, transitive packages or base image packages awaiting updates.
5. **Investigation.** Reviewed installed and fixed versions in the hosted scan and confirmed candidate Python releases on PyPI.
6. **Commands.** `trivy image --input /image.tar --scanners vuln --severity HIGH,CRITICAL --exit-code 1` scans a built archive and fails on high or critical findings. `apt-get upgrade -y` refreshes installed Debian packages against the configured package sources.
7. **Verified cause.** The built image contained package versions that matched the scanner's advisory database. Several entries did not list a fixed Debian package.
8. **Alternatives.** Update packages, switch to another supported base after compatibility testing, or wait for upstream fixes. Suppressing findings would remove evidence.
9. **Selected solution.** Updated fixable Python pins, refreshed Debian packages during the build, and removed unused runtime setuptools. Retained the required scan while allowing synthetic runtime checks to collect independent results.
10. **Changes.** `Dockerfile`, `requirements.txt` and `.github/workflows/ci.yml`.
11. **Verification.** The first scan failure is confirmed. The corrected image and scans need a hosted run.
12. **Prevention.** Review both dependency and image advisories, including transitive libraries and packages inherited from the base.
13. **Beginner explanation.** An image packages the whole runtime. A dependency can be vulnerable even if the project never names it directly.
14. **Interview Q&A.** What do you do when a scan has no fixed version? Confirm affectedness and upstream status, assess replacement or containment, and report the unresolved risk.
15. **Exercise.** Given two synthetic scan entries, look up which has a fixed release and write the verification you would require for each.

## Incident 8 — Hosted tests depended on developer environment values

1. **Problem.** Fourteen tests failed in the first complete hosted pytest execution.
2. **Errors.** Thirteen saw `Google authentication is unavailable`. One saw `REDIS_URL must be a valid Redis URL`.
3. **Concepts.** Hermetic fixtures, process environment, dependency injection and integration test ownership.
4. **Hypotheses.** The real services might have been down, or tests might assume local settings.
5. **Investigation.** Confirmed service preflight and migrations passed, then traced each failed test to its configuration prerequisite.
6. **Commands.** `rg -n 'GOOGLE_CLIENT_ID|REDIS_URL|REDIS_ENABLED' app/core/config.py tests/test_google_auth.py tests/test_rate_limit_config.py` locates each setting and its test fixture.
7. **Verified cause.** The provider-mocked Google tests relied on the application setting being present, and the Redis configuration test enabled Redis without assigning its URL.
8. **Alternatives.** Set synthetic values globally in CI, or scope them to the tests that need them.
9. **Selected solution.** Scoped the values to those tests. Dedicated Redis integrations still use the real service.
10. **Changes.** `tests/test_google_auth.py` and `tests/test_rate_limit_config.py`.
11. **Verification.** The next hosted backend run passed 916 tests with zero failures and skips.
12. **Prevention.** Give tests all configuration they need and run on a fresh runner without developer environment files.
13. **Beginner explanation.** A test that borrows a setting from a laptop can fail on another computer even if the product behaves correctly.
14. **Interview Q&A.** When should a test mock a setting? When the behavior under test requires a specific value and the test owns its configuration scenario.
15. **Exercise.** Write a configuration test that uses a temporary environment variable and verify that the change is restored after the test.

## Incident 9 — Recovery harness expected one event for a two-event mutation

1. **Problem.** The hosted recovery test stopped while checking the outbox during a broker outage.
2. **Error.** The assertion that exactly one row was unpublished failed. The restore and the duplicate request identity assertions had already passed.
3. **Concepts.** Transactional outbox, event sequencing, idempotency and test oracles.
4. **Hypotheses.** The transaction could have duplicated effects, or the test could have expected the wrong number of events.
5. **Investigation.** Traced group creation through its idempotency lookup and both explicit calls that record financial mutations.
6. **Commands.** `rg -n 'record_financial_mutation|idempotency_key' app/services/group_service.py` lists all event recording and request deduplication sites in the service.
7. **Verified cause.** The service creates separate group and owner membership events. The original test counted the operation as one event. The failed run did not capture the actual row count.
8. **Alternatives.** Check only that a row exists, or assert the complete per-group sequence through both outbox and inbox.
9. **Selected solution.** Assert the exact sequences `[1, 2]` before and after delivery.
10. **Changes.** `scripts/k8s_smoke.py`.
11. **Verification.** The corrected recovery assertion is pending hosted execution.
12. **Prevention.** Derive expected events from the business operation and verify identity as well as total count.
13. **Beginner explanation.** Creating a group also makes its creator an owner. The operation emits two records even though the client submits one request.
14. **Interview Q&A.** Does an idempotent API require one event per call? No. It requires the intended effect once, which can include an ordered set of events.
15. **Exercise.** Model a group creation and one retry as an event table and write assertions that would detect a repeated owner membership event.

## Incident 10 — Prometheus unit test stopped after filesystem hardening

1. **Problem.** The monitoring deployments rolled out, but the fixture test stopped the observability step.
2. **Error.** The command wrapper reported `kubectl exec deployment/prometheus failed (exit 1)`. It suppressed the underlying command output.
3. **Concepts.** Read-only container roots, ephemeral mounts, TSDB fixture storage and safe diagnostics.
4. **Hypotheses.** The fixture could be invalid, or `promtool` could need temporary storage unavailable in the hardened container.
5. **Investigation.** Checked the image's Promtool path, the rule file resolver, and Prometheus 3.5.0's test storage implementation.
6. **Commands.** `kubectl exec deployment/prometheus -- promtool test rules /etc/ledgersplit/alert-tests.yml` evaluates synthetic time series against the mounted alert rules.
7. **Evidence.** Upstream test storage calls `os.MkdirTemp`. The failed manifest had a read-only root and no writable `/tmp`. The exact hidden stderr from the failed invocation is unavailable.
8. **Alternatives.** Run the test in a separate disposable workstation, relax the container root, or mount scoped scratch storage.
9. **Selected solution.** Keep the root read-only and give the test a bounded `emptyDir`. Allow diagnostics from this specific command, which reads public synthetic fixtures.
10. **Changes.** Monitoring resources and the hosted monitoring harness.
11. **Verification.** Hosted run 47040327435 passed the amended synthetic rule fixture, scrape checks, dashboard and trace checks, and live database alert firing and recovery. This confirms the corrected setup works. The original stderr remains unavailable.
12. **Prevention.** Inventory runtime write locations before applying read-only roots and use targeted error logging for known public fixtures.
13. **Beginner explanation.** The alert simulator needs a scratch database even though it reads its rules from a file.
14. **Interview Q&A.** Why use a separate writable volume? It limits which paths a hardened container can modify.
15. **Exercise.** Sketch a container with a protected configuration mount and a disposable workspace for generated files.

## 2026-12-03 — Backend advisory and manifest scan triage

The published CI job reported 83 OS findings, while the available table shows 81 package/CVE pairs. Debian confirmed the critical installed libxml2 package is vulnerable. Package metadata traces the dependency through Tesseract's CLI and libarchive. Debian's fixed source is in a different suite and an upgrade within Trixie does not supply that fix. Image candidates still need measured scans, OCR comparison and runtime compatibility.

Trivy KSV-0014 named six supporting containers. Their roots are configured read-only with bounded scratch where required. KSV-0109 matched a literal token duration and public recovery route. Both remain ordinary API environment settings. No scanner exception was added.

The local kubectl render first failed because Windows restricted path resolution. The approved static rerun rendered 32 local, 32 CI and 46 monitoring resources. Checksum-verified Trivy 0.69.3 passed the local manifest gate with zero high or critical findings across 14 files. The Docker daemon was unavailable, leaving image and live workload verification pending. [Investigation and evidence](SECURITY.md)
