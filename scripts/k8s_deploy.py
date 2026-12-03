import argparse
import json
from pathlib import Path
import subprocess
import time

import yaml


ROOT = Path(__file__).resolve().parents[1]
APP_IMAGES = {"ledgersplit-backend", "ledgersplit-frontend"}
DEPENDENCIES = {"db", "redis", "kafka", "mailpit"}
JOB_ORDER = ("database-migration", "kafka-topic-init")
SECRET_KEYS = {"POSTGRES_PASSWORD", "DATABASE_URL", "JWT_SECRET_KEY", "LEDGERSPLIT_PROXY_TOKEN"}


def kubectl(*args, body=None):
    result = subprocess.run(
        ["kubectl", *args], input=body, text=True, cwd=ROOT,
        capture_output=True, timeout=460,
    )
    if result.returncode:
        # kubectl API errors may echo an object, including Secret input.
        operation = args[4] if args[:1] == ("--context",) and args[2:3] == ("-n",) else args[0]
        resource = args[5] if len(args) > 5 and operation in {"get", "wait", "scale", "exec"} else ""
        raise RuntimeError(f"kubectl {operation} {resource} failed (exit {result.returncode})".replace("  ", " "))
    return result.stdout


def render(profile):
    output = kubectl("kustomize", f"k8s/overlays/{profile}")
    return [object_ for object_ in yaml.safe_load_all(output) if object_]


def planned_stages(objects, tag):
    groups = {key: [] for key in ("configuration", "infrastructure", "jobs", "application")}
    for item in objects:
        kind, name = item["kind"], item["metadata"]["name"]
        if kind in {"Deployment", "StatefulSet", "Job"}:
            for container in item["spec"]["template"]["spec"]["containers"]:
                image = container["image"].partition(":")[0]
                if image in APP_IMAGES:
                    container["image"] = f"{image}:{tag}"
                    container["imagePullPolicy"] = "Never"
        if kind == "Job":
            groups["jobs"].append(item)
        elif kind in {"Deployment", "StatefulSet"}:
            stage = "infrastructure" if name in DEPENDENCIES else "application"
            groups[stage].append(item)
        else:
            groups["configuration"].append(item)
    return groups


def deploy(profile, context, tag, secret_file):
    if profile == "ci" and context != "kind-ledgersplit-ci":
        raise ValueError("CI deploys require context kind-ledgersplit-ci")
    if profile == "local" and context not in {"docker-desktop", "kind-ledgersplit-local"}:
        raise ValueError("Select the explicit LedgerSplit local context")
    if len(tag) != 40 or any(character not in "0123456789abcdef" for character in tag):
        raise ValueError("Use a Git SHA image tag")
    keys = {line.partition("=")[0] for line in secret_file.read_text(encoding="utf-8").splitlines()}
    if keys != SECRET_KEYS:
        raise ValueError("Invalid or incomplete secret file")
    namespace = f"ledgersplit-{profile}"
    stages = planned_stages(render(profile), tag)
    jobs = {item["metadata"]["name"]: item for item in stages["jobs"]}
    if set(jobs) != set(JOB_ORDER):
        raise ValueError("Both deployment gate jobs are required")

    def run(*args, body=None):
        return kubectl("--context", context, "-n", namespace, *args, body=body)

    def apply(stage):
        print(f"Applying {stage}", flush=True)
        items = stages[stage]
        run("apply", "-f", "-", body=yaml.safe_dump_all(items))

    def wait_rollout(items):
        for item in items:
            resource = f"{item['kind'].lower()}/{item['metadata']['name']}"
            run("rollout", "status", resource, "--timeout=420s")

    apply("configuration")
    # Create once. Refreshing the Secret separately requires a credential
    # rotation procedure that also changes the persisted database password.
    existing = run("get", "secret", "ledgersplit-secrets", "--ignore-not-found", "-o", "name")
    if not existing.strip():
        run("create", "secret", "generic", "ledgersplit-secrets", f"--from-env-file={secret_file}")
    apply("infrastructure")
    wait_rollout(stages["infrastructure"])
    active = json.loads(run("get", "jobs", "-o", "json"))["items"]
    if any(job.get("status", {}).get("active") for job in active
           if job["metadata"].get("labels", {}).get("app.kubernetes.io/name") in JOB_ORDER):
        raise RuntimeError("Another deployment gate is active")
    for name in JOB_ORDER:
        print(f"Running {name}", flush=True)
        job = jobs[name]
        del job["metadata"]["name"]
        job["metadata"]["generateName"] = f"{name}-"
        resource = run("create", "-f", "-", "-o", "name", body=yaml.safe_dump(job)).strip()
        deadline = time.monotonic() + job["spec"]["activeDeadlineSeconds"] + 20
        while time.monotonic() < deadline:
            state = json.loads(run("get", resource, "-o", "json")).get("status", {})
            conditions = {entry["type"] for entry in state.get("conditions", []) if entry["status"] == "True"}
            if "Failed" in conditions:
                raise RuntimeError(f"Deployment gate failed: {resource}")
            if "Complete" in conditions:
                break
            time.sleep(3)
        else:
            raise RuntimeError(f"Deployment gate timed out: {resource}")
    apply("application")
    wait_rollout(stages["application"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=("local", "ci"), required=True)
    parser.add_argument("--context", required=True)
    parser.add_argument("--image-tag", required=True)
    parser.add_argument("--secret-file", type=Path, required=True)
    args = parser.parse_args()
    deploy(args.profile, args.context, args.image_tag, args.secret_file.resolve())


if __name__ == "__main__":
    main()
