import json
import os
from subprocess import DEVNULL, Popen
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from scripts.k8s_deploy import kubectl


CONTEXT = ["--context", "kind-ledgersplit-ci", "-n", "ledgersplit-ci"]
BASE = "http://127.0.0.1:18080"
NETWORK_PROBE = """
from urllib.error import URLError, HTTPError
from urllib.request import urlopen
assert urlopen('http://frontend/api/health', timeout=10).status == 200
try:
    urlopen('http://backend:8000/health/live', timeout=5)
except HTTPError:
    raise SystemExit('NetworkPolicy permitted HTTP exchange')
except (URLError, TimeoutError):
    print('Direct backend Pod access blocked')
else:
    raise SystemExit('NetworkPolicy failed to block direct backend access')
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
    k("wait", "pod/boundary-probe", "--for=jsonpath={.status.phase}=Succeeded", "--timeout=90s")


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Run this mutation and fault test only in disposable CI")
    test_cni()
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
            for worker in ("document-worker", "kafka-relay", "kafka-consumer", "reconciliation-worker"):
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
            print("Verified network boundary, API, two replicas, workers and persisted synthetic group")
        finally:
            port_forward.terminate()
            port_forward.wait(timeout=10)


if __name__ == "__main__":
    main()
