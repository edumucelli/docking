"""Exercise benchmark reports through the developer command."""

import json
import subprocess
import sys

from tools.benchmarks.experiment import measurements, pair_order, paired_results
from tools.benchmarks.motion import motion_metrics
from tools.benchmarks.runner import public_pyperf


def test_compare_reports_native_timeouts_and_median_change(tmp_path):
    baseline = tmp_path / "baseline"
    candidate = tmp_path / "candidate"
    for directory, samples in (
        (baseline, [100, 200, 300]),
        (candidate, [80, 160, None]),
    ):
        directory.mkdir()
        (directory / "native.json").write_text(
            json.dumps(
                {
                    "environment": {"host": "primary", "backend": "x11"},
                    "observations": [
                        {
                            "workload": "tooltip.open",
                            "profile": "small",
                            "metric": "latency",
                            "unit": "ms",
                            "status": "timeout" if value is None else "ok",
                            "value": value,
                        }
                        for value in samples
                    ],
                }
            )
        )

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.benchmarks",
            "compare",
            str(baseline),
            str(candidate),
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    assert (
        "| tooltip.open | small | latency | ms | 200 | 120 | -40.0% | 0/3 | 1/3 |"
        in (result.stdout)
    )
    assert "| Incomplete run |" in result.stdout


def test_paired_native_metrics_are_unavailable_after_an_interrupted_trial(tmp_path):
    metric = ("native", "tooltip.open", "small", "latency", "ms")
    row = {
        "workload": "tooltip.open",
        "profile": "small",
        "metric": "latency",
        "unit": "ms",
        "status": "ok",
        "value": 18.0,
    }
    (tmp_path / "native.json").write_text(
        json.dumps({"complete": False, "observations": [row]})
    )

    assert measurements(tmp_path) == {metric: None}


def test_public_pyperf_keeps_samples_and_removes_private_metadata(tmp_path):
    raw = tmp_path / "raw.json"
    publication = tmp_path / "components.json"
    raw.write_text(
        json.dumps(
            {
                "version": "1.0",
                "metadata": {"hostname": "private-host", "python_version": "3.13"},
                "benchmarks": [
                    {
                        "metadata": {
                            "name": "search",
                            "python_executable": "/private/python",
                        },
                        "runs": [
                            {
                                "metadata": {"user_directory": "/private/homedir"},
                                "values": [0.02],
                            }
                        ],
                    }
                ],
            }
        )
    )

    public_pyperf(raw, publication)

    assert "private" not in publication.read_text()
    result = json.loads(publication.read_text())
    assert result["metadata"] == {"python_version": "3.13"}
    assert result["benchmarks"][0]["metadata"] == {"name": "search"}
    assert result["benchmarks"][0]["runs"][0]["values"] == [0.02]


def test_paired_experiment_reverses_run_order_and_keeps_delta_direction():
    metric = ("native", "lifecycle.startup", "small", "ready", "ms")
    assert [pair_order(index) for index in range(4)] == [
        ("baseline", "candidate"),
        ("candidate", "baseline"),
        ("baseline", "candidate"),
        ("candidate", "baseline"),
    ]
    result = paired_results(
        [
            {"baseline": {metric: 100}, "candidate": {metric: 90}},
            {"candidate": {metric: 95}, "baseline": {metric: 110}},
        ]
    )
    assert [entry["delta"] for entry in result[0]["pairs"]] == [-10, -15]


def test_continuous_motion_accounts_for_stationary_time_separately():
    ms = 1_000_000
    rest, mid, moving_end, final = (
        (0, 0, 1, 1),
        (1, 0, 2, 1),
        (2, 0, 3, 1),
        (3, 0, 4, 1),
    )
    samples = [
        (0, rest),
        (15 * ms, mid),
        (35 * ms, moving_end),
        (45 * ms, moving_end),
        (55 * ms, final),
        (150 * ms, final),
    ]
    assert motion_metrics([(10 * ms, 10, 1), (40 * ms, 20, 1)], samples) == {
        "first_tracked_motion": 5.0,
        "longest_gap_while_moving": 20.0,
        "settle_after_input": 15.0,
    }
