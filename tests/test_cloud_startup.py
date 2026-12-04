import signal
from unittest.mock import MagicMock, patch

import pytest

from app.cloud_startup import main


@pytest.mark.parametrize("enabled", [False, True])
def test_cloud_startup_processes(monkeypatch, enabled):
    monkeypatch.setenv(
        "LEDGERSPLIT_EMBEDDED_DOCUMENT_WORKER",
        "true" if enabled else "false",
    )
    monkeypatch.setenv("LEDGERSPLIT_REQUIRE_PROXY", "true")

    api = MagicMock()
    worker = MagicMock()

    api.poll.return_value = None
    worker.poll.return_value = None

    handlers = {}

    def register_handler(signum, handler):
        handlers[signum] = handler

    def stop_supervisor(seconds):
        handlers[signal.SIGTERM](signal.SIGTERM, None)

    with (
        patch(
            "app.cloud_startup.subprocess.Popen",
            side_effect=[api, worker],
        ) as popen,
        patch(
            "app.cloud_startup.signal.signal",
            side_effect=register_handler,
        ),
        patch(
            "app.cloud_startup.time.sleep",
            side_effect=stop_supervisor,
        ),
    ):
        assert main() == 0

    assert popen.call_count == (2 if enabled else 1)

    api_command = popen.call_args_list[0].args[0]
    assert "--no-proxy-headers" in api_command

    api.terminate.assert_called_once()
    api.wait.assert_called_once()

    if enabled:
        worker_call = popen.call_args_list[1]

        assert "app.document_worker" in worker_call.args[0]
        assert worker_call.kwargs["env"]["DB_POOL_SIZE"] == "1"
        assert worker_call.kwargs["env"]["DB_MAX_OVERFLOW"] == "0"

        worker.terminate.assert_called_once()
        worker.wait.assert_called_once()


def test_worker_exit_stops_api(monkeypatch):
    monkeypatch.setenv(
        "LEDGERSPLIT_EMBEDDED_DOCUMENT_WORKER", "true"
    )

    api = MagicMock()
    api.poll.return_value = None

    worker = MagicMock()
    worker.poll.return_value = 1
    worker.returncode = 1

    with (
        patch(
            "app.cloud_startup.subprocess.Popen",
            side_effect=[api, worker],
        ),
        patch("app.cloud_startup.signal.signal"),
    ):
        assert main() == 1

    api.terminate.assert_called_once()
    api.wait.assert_called_once()