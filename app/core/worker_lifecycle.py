import os
import signal
import time
from pathlib import Path

from prometheus_client import CollectorRegistry, Gauge, start_http_server

from app.core.worker_health import is_worker_healthy


class WorkerLifecycle:
    def __init__(self):
        self._stopping = False

        heartbeat_path = os.getenv(
            "WORKER_HEARTBEAT_PATH", ""
        ).strip()

        self._heartbeat_path = (
            Path(heartbeat_path)
            if heartbeat_path
            else None
        )

        if self._heartbeat_path is not None:
            self._heartbeat_path.unlink(missing_ok=True)

        metrics_port = os.environ.get("WORKER_METRICS_PORT")
        if metrics_port and self._heartbeat_path:
            max_age = float(os.environ.get("WORKER_HEARTBEAT_MAX_AGE_SECONDS", "180"))
            registry = CollectorRegistry()
            heartbeat = Gauge("ledgersplit_worker_heartbeat_healthy",
                              "Whether this worker has recently completed a cycle", registry=registry)
            heartbeat.set_function(lambda: int(is_worker_healthy(self._heartbeat_path, max_age)))
            start_http_server(int(metrics_port), addr="0.0.0.0", registry=registry)

    @property
    def stopping(self) -> bool:
        return self._stopping

    def request_stop(self, signum=None, frame=None) -> None:
        self._stopping = True

    def install_signal_handlers(self) -> None:
        signal.signal(signal.SIGTERM, self.request_stop)
        signal.signal(signal.SIGINT, self.request_stop)

    def wait(self, seconds: float) -> bool:
        deadline = time.monotonic() + max(0, seconds)

        while not self.stopping:
            remaining = deadline - time.monotonic()

            if remaining <= 0:
                break

            time.sleep(min(remaining, 0.1))

        return self.stopping

    def mark_progress(self) -> None:
        if self._heartbeat_path is None:
            return

        temporary_path = self._heartbeat_path.with_name(
            self._heartbeat_path.name + ".tmp"
        )

        temporary_path.write_text(
            str(time.monotonic()),
            encoding="utf-8",
        )

        temporary_path.replace(self._heartbeat_path)
