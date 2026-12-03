import pytest

from scripts.locust_summary import summarize


HEADER = "Name,Request Count,Failure Count,Requests/s,50%,95%,99%\n"


def test_summary_uses_aggregate_percentiles(tmp_path):
    stats = tmp_path / "run_stats.csv"
    stats.write_text(HEADER + "/one,20,2,2,4,6,8\nAggregated,100,3,10,5,7,9\n")
    assert summarize(stats) == {
        "requests": 100, "failures": 3, "error_rate": 0.03, "requests_per_second": 10,
        "p50_ms": 5, "p95_ms": 7, "p99_ms": 9,
    }


@pytest.mark.parametrize("row", ["", "Aggregated,0,0,0,0,0,0", "Aggregated,1,0,nan,1,2,3", "Aggregated,1,0,1,3,2,1"])
def test_summary_rejects_invalid_runs(tmp_path, row):
    stats = tmp_path / "run_stats.csv"
    stats.write_text(HEADER + row)
    with pytest.raises(ValueError):
        summarize(stats)
