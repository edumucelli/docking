"""Verify native startup observations and report per-host paired changes."""

import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median


def read(path):
    return json.loads(path.read_text())


def measurements(path):
    report = read(path / "native.json")
    assert report["complete"], path
    trials = defaultdict(dict)
    for observation in report["observations"]:
        assert observation["status"] == "ok", (path, observation)
        key = observation["profile"], observation["workload"], observation["trial"]
        trials[key][observation["metric"]] = observation["value"]
    by_metric = defaultdict(list)
    for (profile, workload, _trial), metrics in trials.items():
        if workload.startswith("lifecycle.startup"):
            metrics["usable_dock"] = max(
                metrics["first_dock_pixels"], metrics["functional_readiness"]
            )
        for metric, value in metrics.items():
            by_metric[profile, workload, metric].append(value)
    return {metric: median(values) for metric, values in by_metric.items()}


def experiment(path):
    info = read(path / "experiment.json")
    deltas = defaultdict(list)
    for number, order in enumerate(info["run_order"], start=1):
        pair = path / f"pair-{number:02d}"
        baseline, candidate = (
            measurements(pair / case) for case in ("baseline", "candidate")
        )
        assert baseline.keys() == candidate.keys(), pair
        for key, original in baseline.items():
            deltas[key].append((order[0], candidate[key] - original))
    return deltas


for arg in sys.argv[1:]:
    path = Path(arg)
    print(path)
    for (profile, workload, metric), pairs in sorted(experiment(path).items()):
        if profile == "busy" or metric == "usable_dock":
            values = [value for _, value in pairs]
            first = median(value for order, value in pairs if order == "baseline")
            second = median(value for order, value in pairs if order == "candidate")
            deltas = " ".join(f"{value:+.2f}" for value in values)
            print(
                f"{profile:5} {workload:32} {metric:26} "
                f"median {median(values):+8.2f}  max {max(map(abs, values)):7.2f}  "
                f"order {first:+7.2f} {second:+7.2f}  pairs {deltas}"
            )
