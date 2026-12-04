import os
import signal
import subprocess
import sys
import time


def main():
    api_command = [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "0.0.0.0",
        "--port",
        os.getenv("PORT", "8000"),
        "--no-access-log",
    ]

    if os.getenv("LEDGERSPLIT_REQUIRE_PROXY") == "true":
        api_command.append("--no-proxy-headers")
    else:
        api_command.extend([
            "--proxy-headers",
            "--forwarded-allow-ips",
            os.getenv("FORWARDED_ALLOW_IPS", "127.0.0.1"),
        ])

    embedded_worker = (
        os.getenv("LEDGERSPLIT_EMBEDDED_DOCUMENT_WORKER")
        == "true"
    )

    processes = []
    stopping = False

    def request_stop(signum, frame):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    try:
        processes.append(subprocess.Popen(api_command))
        print("LedgerSplit API started", flush=True)

        if embedded_worker and not stopping:
            worker_env = os.environ.copy()
            worker_env["DB_POOL_SIZE"] = "1"
            worker_env["DB_MAX_OVERFLOW"] = "0"
            worker_env["WORKER_HEARTBEAT_PATH"] = (
                "/tmp/ledgersplit-document-heartbeat"
            )
            worker_env.pop("WORKER_METRICS_PORT", None)

            processes.append(
                subprocess.Popen(
                    [sys.executable, "-m", "app.document_worker"],
                    env=worker_env,
                )
            )
            print("LedgerSplit OCR worker started", flush=True)

        while not stopping:
            for process in processes:
                if process.poll() is not None:
                    print(
                        "LedgerSplit child process exited",
                        flush=True,
                    )
                    return process.returncode or 1

            time.sleep(0.5)

        return 0

    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()

        deadline = time.monotonic() + 20

        for process in processes:
            try:
                process.wait(
                    timeout=max(0, deadline - time.monotonic())
                )
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    sys.exit(main())