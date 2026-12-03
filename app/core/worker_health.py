import math
import os
import time
from pathlib import Path


def is_worker_healthy(path, max_age_seconds):
    try:
        if (
            not math.isfinite(max_age_seconds)
            or max_age_seconds <= 0
        ):
            return False

        timestamp = float(
            Path(path).read_text(encoding="utf-8")
        )

        age = time.monotonic() - timestamp

        return (
            math.isfinite(age)
            and 0 <= age <= max_age_seconds
        )

    except (OSError, ValueError, TypeError):
        return False


def main():
    path = os.getenv("WORKER_HEARTBEAT_PATH", "")

    try:
        max_age = float(
            os.getenv(
                "WORKER_HEARTBEAT_MAX_AGE_SECONDS",
                "180",
            )
        )

    except ValueError:
        return 1

    if not path:
        return 1

    return 0 if is_worker_healthy(path, max_age) else 1


if __name__ == "__main__":
    raise SystemExit(main())