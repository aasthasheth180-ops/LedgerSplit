import time

import pytest

from app.core.worker_lifecycle import WorkerLifecycle
from app.core.worker_health import is_worker_healthy, main


def test_worker_writes_heartbeat(monkeypatch, tmp_path):
    path = tmp_path / "heartbeat"

    monkeypatch.setenv(
        "WORKER_HEARTBEAT_PATH", str(path)
    )

    lifecycle = WorkerLifecycle()
    lifecycle.mark_progress()

    assert path.exists()
    assert is_worker_healthy(path, 180)


def test_worker_heartbeat_disabled(monkeypatch):
    monkeypatch.delenv(
        "WORKER_HEARTBEAT_PATH", raising=False
    )

    lifecycle = WorkerLifecycle()
    lifecycle.mark_progress()


def test_worker_heartbeat_updated(monkeypatch, tmp_path):
    path = tmp_path / "heartbeat"

    monkeypatch.setenv(
        "WORKER_HEARTBEAT_PATH", str(path)
    )

    lifecycle = WorkerLifecycle()

    lifecycle.mark_progress()
    first = float(path.read_text())

    lifecycle.mark_progress()
    second = float(path.read_text())

    assert second >= first
    assert not path.with_suffix(".tmp").exists()


def test_missing_heartbeat_is_unhealthy(tmp_path):
    path = tmp_path / "missing"

    assert not is_worker_healthy(path, 180)


def test_stale_heartbeat_is_unhealthy(tmp_path):
    path = tmp_path / "heartbeat"

    path.write_text(str(time.monotonic() - 300))

    assert not is_worker_healthy(path, 180)


@pytest.mark.parametrize(
    "value",
    ["invalid", "", "nan", "inf", "-inf"],
)
def test_invalid_heartbeat_is_unhealthy(tmp_path, value):
    path = tmp_path / "heartbeat"
    path.write_text(value)

    assert not is_worker_healthy(path, 180)


def test_future_heartbeat_is_unhealthy(tmp_path):
    path = tmp_path / "heartbeat"

    path.write_text(str(time.monotonic() + 300))

    assert not is_worker_healthy(path, 180)


@pytest.mark.parametrize(
    "max_age",
    [0, -1, float("nan"), float("inf")],
)
def test_invalid_heartbeat_max_age(tmp_path, max_age):
    path = tmp_path / "heartbeat"
    path.write_text(str(time.monotonic()))

    assert not is_worker_healthy(path, max_age)


def test_health_command_success(monkeypatch, tmp_path):
    path = tmp_path / "heartbeat"
    path.write_text(str(time.monotonic()))

    monkeypatch.setenv(
        "WORKER_HEARTBEAT_PATH", str(path)
    )
    monkeypatch.setenv(
        "WORKER_HEARTBEAT_MAX_AGE_SECONDS", "180"
    )

    assert main() == 0


def test_health_command_failure(monkeypatch, tmp_path):
    path = tmp_path / "missing"

    monkeypatch.setenv(
        "WORKER_HEARTBEAT_PATH", str(path)
    )

    assert main() == 1


def test_health_command_invalid_timeout(monkeypatch):
    monkeypatch.setenv(
        "WORKER_HEARTBEAT_MAX_AGE_SECONDS", "invalid"
    )

    assert main() == 1

def test_worker_removes_stale_heartbeat_on_startup(
    monkeypatch, tmp_path
):
    path = tmp_path / "heartbeat"
    path.write_text(str(time.monotonic()))

    monkeypatch.setenv(
        "WORKER_HEARTBEAT_PATH", str(path)
    )

    lifecycle = WorkerLifecycle()

    assert not path.exists()

    lifecycle.mark_progress()

    assert is_worker_healthy(path, 180)


def test_worker_heartbeat_missing_until_progress(
    monkeypatch, tmp_path
):
    path = tmp_path / "heartbeat"

    monkeypatch.setenv(
        "WORKER_HEARTBEAT_PATH", str(path)
    )

    lifecycle = WorkerLifecycle()

    assert not is_worker_healthy(path, 180)

    lifecycle.mark_progress()

    assert is_worker_healthy(path, 180)

def test_heartbeat_write_failure_is_not_silent(
    monkeypatch, tmp_path
):
    path = tmp_path / "missing_directory" / "heartbeat"

    monkeypatch.setenv(
        "WORKER_HEARTBEAT_PATH", str(path)
    )

    lifecycle = WorkerLifecycle()

    with pytest.raises(OSError):
        lifecycle.mark_progress()

    assert not is_worker_healthy(path, 180)


def test_heartbeat_with_file_extension(
    monkeypatch, tmp_path
):
    path = tmp_path / "worker.heartbeat"

    monkeypatch.setenv(
        "WORKER_HEARTBEAT_PATH", str(path)
    )

    lifecycle = WorkerLifecycle()
    lifecycle.mark_progress()

    assert is_worker_healthy(path, 180)

    assert not (
        tmp_path / "worker.heartbeat.tmp"
    ).exists()