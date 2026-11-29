"""Exercise benchmark reports through the developer command."""

import json
import subprocess
import sys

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
