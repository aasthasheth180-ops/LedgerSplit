import json
from unittest.mock import Mock

import pytest

from scripts import k8s_deploy


@pytest.mark.parametrize("failed_gate", [None, "database-migration", "kafka-topic-init"])
def test_rollout_waits_for_both_gates(tmp_path, monkeypatch, failed_gate):
    secrets = tmp_path / "synthetic.env"
    secrets.write_text("\n".join(f"{key}=test" for key in k8s_deploy.SECRET_KEYS))
    jobs = [
        {"metadata": {"name": name}, "spec": {"activeDeadlineSeconds": 5}}
        for name in k8s_deploy.JOB_ORDER
    ]
    app = {"kind": "Deployment", "metadata": {"name": "backend"}}
    monkeypatch.setattr(k8s_deploy, "render", Mock(return_value=[]))
    monkeypatch.setattr(k8s_deploy, "planned_stages", Mock(return_value={
        "configuration": [], "infrastructure": [], "jobs": jobs, "application": [app],
    }))
    calls = []

    def fake_kubectl(*args, body=None):
        command = args[4:]
        calls.append((command, body))
        if command[:2] == ("get", "secret"):
            return "secret/ledgersplit-secrets"
        if command[:2] == ("get", "jobs"):
            return '{"items":[]}'
        if command[:2] == ("create", "-f"):
            return "job/" + k8s_deploy.yaml.safe_load(body)["metadata"]["generateName"].rstrip("-")
        if command[0] == "get" and command[1].startswith("job/"):
            state = "Failed" if command[1] == f"job/{failed_gate}" else "Complete"
            return json.dumps({"status": {"conditions": [{"type": state, "status": "True"}]}})
        return ""

    monkeypatch.setattr(k8s_deploy, "kubectl", fake_kubectl)
    options = ("ci", "kind-ledgersplit-ci", "0" * 40, secrets)
    if failed_gate:
        with pytest.raises(RuntimeError, match="Deployment gate failed"):
            k8s_deploy.deploy(*options)
    else:
        k8s_deploy.deploy(*options)
    assert any(command[:3] == ("rollout", "status", "deployment/backend") for command, _ in calls) == (failed_gate is None)
    created = [
        k8s_deploy.yaml.safe_load(body)["metadata"]["generateName"].rstrip("-")
        for command, body in calls if command[:2] == ("create", "-f")
    ]
    expected = k8s_deploy.JOB_ORDER[:1] if failed_gate == "database-migration" else k8s_deploy.JOB_ORDER
    assert tuple(created) == expected
