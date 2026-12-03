from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import os
from subprocess import DEVNULL, Popen
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from unittest.mock import patch

from scripts import k8s_deploy
from scripts.k8s_deploy import ROOT, kubectl


CONTEXT = ["--context", "kind-ledgersplit-ci", "-n", "ledgersplit-ci"]
BASE = "http://127.0.0.1:18080"
NETWORK_PROBE = """
import json
from socket import timeout
from urllib.error import URLError, HTTPError
from urllib.request import Request, urlopen
assert urlopen('http://frontend/api/health', timeout=10).status == 200
try:
    urlopen('http://backend:8000/health/live', timeout=5)
except HTTPError:
    raise SystemExit('NetworkPolicy permitted HTTP exchange')
except URLError as error:
    assert isinstance(error.reason, timeout), type(error.reason).__name__
except TimeoutError:
    pass
else:
    raise SystemExit('NetworkPolicy failed to block direct backend access')

def register(sequence):
    request = Request('http://frontend/api/auth/register', data=json.dumps({
        'email': f'policy-smoke-{sequence}@example.com',
        'full_name': 'Synthetic Policy Probe',
        'password': 'SyntheticPolicyFixture123!',
    }).encode(), headers={
        'Content-Type': 'application/json',
        'Origin': 'http://localhost:8080',
        'X-Forwarded-For': f'192.0.2.{sequence}',
        'X-LedgerSplit-Client-IP': f'198.51.100.{sequence}',
        'X-LedgerSplit-Proxy-Token': '0' * 64,
    })
    try:
        with urlopen(request, timeout=10) as response:
            return response.status
    except HTTPError as error:
        return error.code

assert [register(index) for index in range(1, 12)] == [201] * 10 + [429]
print('Policy blocked direct access and forged addresses did not rotate the registration rate limit')
"""


def k(*args, body=None):
    return kubectl(*CONTEXT, *args, body=body)


def http(path, *, body=None, headers=None):
    request = Request(
        BASE + path, data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    with urlopen(request, timeout=5) as response:
        return json.load(response)


def wait_ready():
    for _ in range(24):
        try:
            if http("/api/health/ready") == {"status": "ready"}:
                return
        except (HTTPError, URLError, TimeoutError):
            time.sleep(1)
    raise RuntimeError("Frontend API proxy never became ready")


def test_cni():
    pod = {
        "apiVersion": "v1", "kind": "Pod",
        "metadata": {"name": "boundary-probe", "labels": {"app": "boundary-probe"}},
        "spec": {
            "restartPolicy": "Never", "automountServiceAccountToken": False,
            "containers": [{
                "name": "probe", "image": "ledgersplit-backend:" + os.environ["GITHUB_SHA"],
                "imagePullPolicy": "Never", "command": ["python", "-c", NETWORK_PROBE],
            }],
        },
    }
    k("create", "-f", "-", body=json.dumps(pod))
    try:
        k("wait", "pod/boundary-probe", "--for=jsonpath={.status.phase}=Succeeded", "--timeout=90s")
    except RuntimeError:
        print(k("logs", "pod/boundary-probe").strip())
        raise
    print(k("logs", "pod/boundary-probe").strip())


def verify_application_proxy():
    probe = """
from urllib.error import HTTPError
from urllib.request import Request, urlopen
request = Request('http://127.0.0.1:8000/health', headers={
    'Forwarded': 'for=192.0.2.1',
    'X-LedgerSplit-Client-IP': '198.51.100.1',
    'X-LedgerSplit-Proxy-Token': '0' * 64,
})
try:
    urlopen(request, timeout=5)
except HTTPError as error:
    assert error.code == 403, error.code
else:
    raise SystemExit('Business endpoint accepted an unauthenticated proxy assertion')
"""
    k("exec", "deployment/backend", "--", "python", "-c", probe)
    print("Verified application-level proxy authentication inside the network boundary")


def verify_backup(group_id):
    command = """
set -eu
PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U ledger -d ledger -Fc -f /tmp/synthetic-checkpoint.dump
PGPASSWORD="$POSTGRES_PASSWORD" createdb -U ledger ledgersplit_restore_probe
PGPASSWORD="$POSTGRES_PASSWORD" pg_restore -U ledger -d ledgersplit_restore_probe --exit-on-error /tmp/synthetic-checkpoint.dump
PGPASSWORD="$POSTGRES_PASSWORD" psql -U ledger -d ledgersplit_restore_probe -Atqc \
  "SELECT count(*) FROM groups WHERE id = $1 AND name = 'Synthetic cluster group'"
"""
    restored = k("exec", "statefulset/db", "--", "sh", "-ec", command, "restore", str(int(group_id)))
    assert restored.strip() == "1", "Synthetic group missing from restored database"
    print("Restored synthetic PostgreSQL dump into a separate database")


def verify_failed_gate():
    def backend_generation():
        return k("get", "deployment/backend", "-o", "jsonpath={.metadata.generation}")

    generation = backend_generation()
    objects = k8s_deploy.render("ci")
    for item in objects:
        if item["kind"] == "Job" and item["metadata"]["name"] == "database-migration":
            item["spec"].update(backoffLimit=0, activeDeadlineSeconds=45)
            container = item["spec"]["template"]["spec"]["containers"][0]
            container.update(command=["python", "-c"], args=["raise SystemExit(42)"])
        if item["kind"] == "Deployment" and item["metadata"]["name"] == "backend":
            item["spec"]["template"]["metadata"]["annotations"] = {"ledgersplit.test/gating": "must-not-apply"}
    with patch.object(k8s_deploy, "render", return_value=objects):
        try:
            k8s_deploy.deploy("ci", CONTEXT[1], os.environ["GITHUB_SHA"],
                              ROOT / "k8s/overlays/ci/secrets.env")
        except RuntimeError as error:
            assert "Deployment gate failed: job.batch/database-migration-" in str(error)
        else:
            raise AssertionError("Forced migration failure did not block application updates")
    assert backend_generation() == generation
    print("Forced database migration failure left the backend deployment unchanged")


@contextmanager
def paused_dependency(name):
    resource = f"statefulset/{name}"
    k("scale", resource, "--replicas=0")
    try:
        k("wait", f"pod/{name}-0", "--for=delete", "--timeout=120s")
        yield
    finally:
        k("scale", resource, "--replicas=1")
        k("rollout", "status", resource, "--timeout=180s")


def verify_dependency_recovery(headers):
    with paused_dependency("redis"):
        assert isinstance(http("/api/groups", headers=headers), list)
        with paused_dependency("kafka"):
            def create():
                return http("/api/groups", body={"name": "Synthetic outbox outage"},
                            headers={**headers, "Idempotency-Key": "ci-outbox-recovery"})

            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(lambda _: create(), range(4)))
            group_id = int(results[0]["id"])
            assert {item["id"] for item in results} == {group_id}

            def recorded_at(table, condition):
                query = f"SELECT sequence FROM {table} WHERE group_id={group_id} AND {condition} ORDER BY sequence"
                result = k("exec", "statefulset/db", "--", "psql", "-U", "ledger",
                           "-d", "ledger", "-Atqc", query)
                return [int(sequence) for sequence in result.splitlines()]

            expected_sequences = [1, 2]  # Group creation and owner membership.
            assert recorded_at("financial_outbox", "published_at IS NULL") == expected_sequences
        deadline = time.monotonic() + 140
        while time.monotonic() < deadline:
            if recorded_at("financial_inbox", "TRUE") == expected_sequences:
                assert recorded_at("financial_outbox", "published_at IS NOT NULL") == expected_sequences
                break
            time.sleep(4)
        else:
            raise AssertionError("The persisted event did not arrive after Kafka recovered")
    assert any(group["id"] == group_id for group in http("/api/groups", headers=headers))
    print("Verified Redis fallback, duplicate concurrent requests and durable outbox recovery")


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Run this mutation and fault test only in disposable CI")
    test_cni()
    verify_application_proxy()
    k("scale", "deployment/backend", "--replicas=2")
    k("rollout", "status", "deployment/backend", "--timeout=120s")
    with Popen(["kubectl", *CONTEXT, "port-forward", "svc/frontend", "18080:80"],
               stdout=DEVNULL, stderr=DEVNULL) as port_forward:
        try:
            wait_ready()
            origin = {"Origin": "http://localhost:8080", "X-Forwarded-For": "192.0.2.4"}
            assert http("/api/health", headers=origin)["status"] == "healthy"
            account = {"email": "cluster-smoke@example.com", "full_name": "Synthetic Cluster Fixture",
                       "password": "SyntheticClusterFixture123!"}
            http("/api/auth/register", body=account, headers=origin)
            login = http("/api/auth/login", body=account, headers=origin)
            authenticated = {"Authorization": "Bearer " + login["access_token"], **origin}
            group = http("/api/groups", body={"name": "Synthetic cluster group"}, headers=authenticated)
            for worker in ("reminder-worker", "document-worker", "kafka-relay",
                           "kafka-consumer", "reconciliation-worker"):
                k("rollout", "restart", f"deployment/{worker}")
                k("rollout", "status", f"deployment/{worker}", "--timeout=160s")
            k("rollout", "restart", "deployment/backend")
            k("rollout", "status", "deployment/backend", "--timeout=120s")
            k("rollout", "undo", "deployment/backend")
            k("rollout", "status", "deployment/backend", "--timeout=120s")
            k("rollout", "restart", "statefulset/db")
            k("rollout", "status", "statefulset/db", "--timeout=160s")
            wait_ready()
            assert any(item["id"] == group["id"] for item in http("/api/groups", headers=authenticated))
            verify_backup(group["id"])
            verify_dependency_recovery(authenticated)
            print("Verified network boundary, API, two replicas, workers and persisted synthetic group")
        finally:
            port_forward.terminate()
            port_forward.wait(timeout=10)
    verify_failed_gate()


if __name__ == "__main__":
    main()
