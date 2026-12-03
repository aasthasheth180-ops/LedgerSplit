"""Install and verify optional observability on the disposable CI cluster."""

from contextlib import ExitStack, contextmanager
import json
import os
from subprocess import DEVNULL, Popen
import time
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

import yaml

from scripts.k8s_deploy import ROOT, render
from scripts.k8s_smoke import CONTEXT, k


def monitoring_objects(namespace):
    objects = render("monitoring")
    for resource in objects:
        resource["metadata"]["namespace"] = namespace
        if resource["kind"] == "RoleBinding":
            for subject in resource["subjects"]:
                subject["namespace"] = namespace
    grafana = ROOT / "monitoring" / "grafana"
    provider = yaml.safe_load((grafana / "provisioning/dashboards/dashboards.yml").read_text(encoding="utf-8"))
    provider["providers"][0]["options"]["path"] = "/etc/grafana/provisioning/dashboards/content"
    objects.append({
        "apiVersion": "v1", "kind": "ConfigMap",
        "metadata": {"name": "ledgersplit-grafana-assets", "namespace": namespace},
        "data": {
            "datasource": (grafana / "provisioning/datasources/prometheus.yml").read_text(encoding="utf-8"),
            "provider": yaml.safe_dump(provider),
            "dashboard": (grafana / "dashboards/ledgersplit-overview.json").read_text(encoding="utf-8"),
        },
    })
    return objects


@contextmanager
def forward(name, ports):
    with Popen(["kubectl", *CONTEXT, "port-forward", f"deployment/{name}", ports],
               stdout=DEVNULL, stderr=DEVNULL) as process:
        try:
            yield
        finally:
            process.terminate()
            process.wait(timeout=10)


def wait_for_json(port, path, predicate):
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        try:
            with urlopen(f"http://127.0.0.1:{port}{path}", timeout=3) as reply:
                if predicate(json.load(reply)):
                    return
        except (URLError, TimeoutError):
            pass
        time.sleep(2)
    raise RuntimeError(f"Observability acceptance did not pass on loopback port {port}")


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Monitoring acceptance requires disposable hosted CI")
    resources = monitoring_objects("ledgersplit-ci")
    k("apply", "--dry-run=server", "-f", "-", body=yaml.safe_dump_all(resources))
    k("apply", "-f", "-", body=yaml.safe_dump_all(resources))
    for name in ("prometheus", "grafana", "jaeger"):
        k("rollout", "status", f"deployment/{name}", "--timeout=120s")
    k("set", "env", "deployment/backend", "OTEL_ENABLED=true",
      "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://jaeger:4318/v1/traces")
    k("rollout", "status", "deployment/backend", "--timeout=120s")
    with ExitStack() as forwards:
        for name, ports in (("frontend", "18081:8080"), ("prometheus", "19090:9090"),
                            ("grafana", "13000:3000"), ("jaeger", "16686:16686")):
            forwards.enter_context(forward(name, ports))
        wait_for_json(18081, "/api/health", lambda response: response["status"] == "healthy")
        query = urlencode({"query": 'count(up{job="ledgersplit-pods"} == 1)'})
        wait_for_json(19090, f"/api/v1/query?{query}",
                      lambda response: any(float(row["value"][1]) >= 2 for row in response["data"]["result"]))
        workers = urlencode({"query": "count(ledgersplit_worker_heartbeat_healthy == 1)"})
        wait_for_json(19090, f"/api/v1/query?{workers}",
                      lambda response: any(float(row["value"][1]) >= 5 for row in response["data"]["result"]))
        wait_for_json(13000, "/api/search?type=dash-db", bool)
        wait_for_json(16686, "/api/services", lambda response: "ledgersplit-api" in response["data"])
    print("Verified API and five worker scrape targets, Grafana dashboard and Jaeger service traces")


if __name__ == "__main__":
    main()
