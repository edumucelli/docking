"""Measure independent pairs in alternating order and report their deltas."""

from __future__ import annotations

import json
from pathlib import Path
from statistics import median
from typing import Any

from tools.benchmarks.report import display, native_complete, native_groups
from tools.benchmarks.runner import ROOT, revision, run

Metric = tuple[str, str, str, str, str]


def pair_order(index: int) -> tuple[str, str]:
    return ("candidate", "baseline") if index % 2 else ("baseline", "candidate")


def measurements(directory: Path) -> dict[Metric, float | None]:
    results: dict[Metric, float | None] = {}
    components = directory / "components.json"
    if components.is_file():
        import pyperf

        suite = pyperf.BenchmarkSuite.load(str(components))
        for benchmark in suite.get_benchmarks():
            unit = benchmark.get_unit()
            value = benchmark.mean()
            if unit == "second":
                unit, value = "ms", value * 1000
            results["component", benchmark.get_name(), "", "mean", unit] = value
    native = directory / "native.json"
    if native.is_file():
        payload = json.loads(native.read_text())
        complete = native_complete(payload)
        groups = native_groups(payload)
        for (workload, profile, metric, unit), samples in groups.items():
            completed = [value for value in samples if value is not None]
            results["native", workload, profile, metric, unit] = (
                median(completed)
                if complete and completed and len(completed) == len(samples)
                else None
            )
    return results


def paired_results(
    pairs: list[dict[str, dict[Metric, float | None]]],
) -> list[dict[str, Any]]:
    metrics = sorted(
        {metric for pair in pairs for results in pair.values() for metric in results}
    )
    results = []
    for metric in metrics:
        values = []
        for pair in pairs:
            baseline = pair["baseline"].get(metric)
            candidate = pair["candidate"].get(metric)
            delta = (
                None if baseline is None or candidate is None else candidate - baseline
            )
            values.append(
                {"baseline": baseline, "candidate": candidate, "delta": delta}
            )
        results.append({"metric": list(metric), "pairs": values})
    return results


def render_report(metadata: dict[str, Any], results: list[dict[str, Any]]) -> str:
    lines = [
        "# Paired benchmark experiment",
        "",
        (
            f"Host **{metadata['host']}**, topic **{metadata['topic']}**. "
            f"Baseline `{metadata['baseline']}` and candidate "
            f"`{metadata['candidate']}`."
        ),
        "",
        (
            "Within each pair, the delta is candidate minus baseline. Component values "
            "are run means. Native values are run medians. Incomplete native runs "
            "leave their deltas unavailable."
        ),
        "",
        "| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |",
        "| --- | --- | --- | --- | --- | --- | ---: |",
    ]
    for row in results:
        values = [pair["delta"] for pair in row["pairs"]]
        completed = [value for value in values if value is not None]
        center = (
            median(completed) if completed and len(completed) == len(values) else None
        )
        lines.append(
            f"| {' | '.join(row['metric'])} | {', '.join(map(display, values))} | "
            f"{display(center)} |"
        )
    return "\n".join(lines) + "\n"


def experiment(
    baseline: Path,
    candidate: Path | None,
    output: Path,
    host: str,
    topic: str,
    pairs: int,
    quick: bool,
    suite: str = "all",
    *,
    idle_seconds: float | None = None,
) -> int:
    if pairs < 2:
        raise ValueError(
            "An experiment needs at least two pairs to reverse the run order"
        )
    target = baseline if candidate is None else candidate
    targets = {"baseline": baseline, "candidate": target}
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError(
            "--output must be empty; use a new directory for each experiment"
        )
    metadata = {
        "host": host,
        "topic": topic,
        "suite": suite,
        "quick": quick,
        "idle_seconds": idle_seconds,
        "harness_commit": revision(ROOT),
        "baseline": revision(baseline),
        "candidate": revision(target),
        "run_order": [list(pair_order(index)) for index in range(pairs)],
    }
    (output / "experiment.json").write_text(json.dumps(metadata, indent=2) + "\n")
    status = 0
    measures = []
    for index in range(pairs):
        destinations = {}
        for role in pair_order(index):
            destination = output / f"pair-{index + 1:02d}" / role
            print(f"Pair {index + 1}/{pairs} · {role}", flush=True)
            status |= run(
                targets[role],
                destination,
                host,
                suite,
                quick,
                topic,
                paired=True,
                idle_seconds=idle_seconds,
            )
            destinations[role] = measurements(destination)
        measures.append(destinations)
        results = paired_results(measures)
        (output / "pairs.json").write_text(json.dumps(results, indent=2) + "\n")
        (output / "comparison.md").write_text(render_report(metadata, results))
    return status
