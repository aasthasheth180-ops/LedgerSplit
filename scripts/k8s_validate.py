import argparse
from pathlib import Path

from scripts.k8s_deploy import ROOT, SECRET_KEYS, render


def matches(selector, labels):
    if any(labels.get(k) != v for k, v in selector.get("matchLabels", {}).items()):
        return False
    for item in selector.get("matchExpressions", []):
        value, operation = labels.get(item["key"]), item["operator"]
        values = item.get("values", [])
        if operation == "In" and value not in values:
            return False
        if operation == "NotIn" and value in values:
            return False
        if operation == "Exists" and value is None:
            return False
        if operation == "DoesNotExist" and value is not None:
            return False
    return True


def validate(objects):
    identities = set()
    workload = []
    configs = {}
    for item in objects:
        metadata = item["metadata"]
        kind = item["kind"]
        identity = (kind, metadata.get("namespace"), metadata["name"])
        assert identity not in identities, f"Duplicate resource {identity}"
        identities.add(identity)
        if kind == "ConfigMap":
            configs[metadata["name"]] = item.get("data", {})
        if kind in {"Job", "Deployment", "StatefulSet"}:
            workload.append(item)

    templates = [item["spec"]["template"] for item in workload]
    for item in workload:
        spec = item["spec"]
        name, kind = item["metadata"]["name"], item["kind"]
        pod = spec["template"]["spec"]
        assert kind != "Job" or spec.get("activeDeadlineSeconds", 0) > 0, name
        if "selector" in spec:
            assert matches(spec["selector"], spec["template"]["metadata"]["labels"]), name
        volumes = {volume["name"] for volume in pod.get("volumes", [])}
        for volume in pod.get("volumes", []):
            if "configMap" in volume:
                assert volume["configMap"]["name"] in configs, name
        if kind == "StatefulSet":
            assert any(identity[0] == "Service" and identity[2] == spec["serviceName"]
                       for identity in identities), name
            for claim in spec["volumeClaimTemplates"]:
                volumes.add(claim["metadata"]["name"])
                assert claim["spec"]["resources"]["requests"]["storage"], name
        for container in (*pod["containers"], *pod.get("initContainers", [])):
            assert container.get("securityContext", {}).get("readOnlyRootFilesystem") is True, (
                name, container["name"]
            )
        for container in pod["containers"]:
            assert not container["image"].endswith(":latest"), name
            for key in ("requests", "limits"):
                assert {"cpu", "memory"} <= container["resources"][key].keys(), name
            if kind != "Job":
                assert container.get("readinessProbe"), name
            for mounted in container.get("volumeMounts", []):
                assert mounted["name"] in volumes, name
            for reference in container.get("envFrom", []):
                if "configMapRef" in reference:
                    assert reference["configMapRef"]["name"] in configs, name
            for var in container.get("env", []):
                source = var.get("valueFrom", {})
                if "secretKeyRef" in source:
                    reference = source["secretKeyRef"]
                    assert reference["name"] == "ledgersplit-secrets" and reference["key"] in SECRET_KEYS, name

    for item in objects:
        spec = item.get("spec", {})
        name = item["metadata"]["name"]
        if item["kind"] == "Service" and spec.get("selector"):
            selected = [template for template in templates
                        if matches({"matchLabels": spec["selector"]}, template["metadata"]["labels"])]
            assert selected, f"No workload matches service {name}"
            for template in selected:
                ports = [
                    port for container in template["spec"]["containers"]
                    for port in container.get("ports", [])
                ]
                for port in spec["ports"]:
                    target = port.get("targetPort", port["port"])
                    assert any(target in (declared.get("name"), declared["containerPort"])
                               for declared in ports), (name, target)
        if item["kind"] == "NetworkPolicy":
            assert any(matches(spec["podSelector"], template["metadata"]["labels"])
                       for template in templates), name


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("profiles", nargs="*", default=["local", "ci"])
    args = parser.parse_args()
    for profile in args.profiles:
        if profile == "monitoring":
            from scripts.k8s_monitoring import monitoring_objects

            objects = render("local") + monitoring_objects("ledgersplit-local")
        else:
            objects = render(profile)
        validate(objects)
        print(f"{profile}: validated {len(objects)} objects")
    for path in (ROOT / "k8s").rglob("*"):
        if path.suffix not in {".yaml", ".yml", ".template", ".md"}:
            continue
        assert all(line.rstrip() == line for line in path.read_text(encoding="utf-8").splitlines()), path


if __name__ == "__main__":
    main()
