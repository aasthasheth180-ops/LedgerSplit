"""Summarize a Locust statistics CSV without exporting request records."""

import argparse
import csv
import json
import math
from pathlib import Path


def summarize(path: Path) -> dict:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row["Name"] == "Aggregated"]
    if len(rows) != 1:
        raise ValueError("Expected exactly one Locust Aggregated row")
    row = rows[0]
    requests, failures = int(row["Request Count"]), int(row["Failure Count"])
    if requests <= 0 or not 0 <= failures <= requests:
        raise ValueError("Expected a non-empty run with valid request and failure counts")
    measurements = {
        "requests_per_second": float(row["Requests/s"]),
        "p50_ms": float(row["50%"]),
        "p95_ms": float(row["95%"]),
        "p99_ms": float(row["99%"]),
    }
    if any(not math.isfinite(value) or value < 0 for value in measurements.values()):
        raise ValueError("Expected finite, non-negative measurements")
    if not measurements["p50_ms"] <= measurements["p95_ms"] <= measurements["p99_ms"]:
        raise ValueError("Expected increasing latency percentiles")
    return {
        "requests": requests,
        "failures": failures,
        "error_rate": failures / requests,
        **measurements,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stats_csv", type=Path)
    args = parser.parse_args()
    try:
        metrics = summarize(args.stats_csv)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"Unable to read a valid Locust aggregate ({type(exc).__name__}).\n")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
