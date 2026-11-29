"""Produce public benchmark comparisons from raw observations."""

from __future__ import annotations

import json
import shutil
import statistics
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Any

ObservationGroup = tuple[str, str, str, str]


def native_complete(payload: dict[str, Any]) -> bool:
    rows = payload["observations"]
    return bool(
        payload.get("complete", True)
        and rows
        and all(row["status"] == "ok" for row in rows)
    )


def native_groups(
    payload: dict[str, Any],
) -> dict[ObservationGroup, list[float | None]]:
    groups: dict[ObservationGroup, list[float | None]] = defaultdict(list)
    for row in payload["observations"]:
        key = (row["workload"], row["profile"], row["metric"], row["unit"])
        groups[key].append(row["value"] if row["status"] == "ok" else None)
    return groups


def summarize(samples: list[float | None]) -> tuple[float | None, float | None, int]:
    completed = [sample for sample in samples if sample is not None]
    p95 = (
        statistics.quantiles(completed, n=20, method="inclusive")[-1]
        if len(completed) > 1
        else next(iter(completed), None)
    )
    return (
        statistics.median(completed) if completed else None,
        p95,
        len(samples) - len(completed),
    )


def display(value: float | None) -> str:
    return "—" if value is None else f"{value:.4g}"


def compare_native(baseline: Path, candidate: Path, repeat: Path | None) -> str:
    before = json.loads(baseline.read_text())
    after = json.loads(candidate.read_text())
    if before["environment"] != after["environment"]:
        raise ValueError("Native runs use different benchmark environments")
    old_groups = native_groups(before)
    new_groups = native_groups(after)
    complete = native_complete(before) and native_complete(after)
    repeat_groups = None
    if repeat is not None:
        repeated = json.loads(repeat.read_text())
        if repeated["environment"] != before["environment"]:
            raise ValueError("Baseline repeat uses a different native environment")
        complete = complete and native_complete(repeated)
        repeat_groups = native_groups(repeated)
    rows = [
        "## Native observations",
        "",
        (
            "| Workload | Profile | Metric | Unit | Baseline median | Candidate median"
            " | Change | Baseline incomplete | Candidate incomplete | Baseline p95"
            " | Candidate p95 | Absolute change | Baseline repeat shift | Assessment |"
        ),
        (
            "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
            " ---: | ---: | --- |"
        ),
    ]
    for key in sorted(old_groups.keys() | new_groups.keys()):
        old = old_groups.get(key, [])
        new = new_groups.get(key, [])
        old_median, old_p95, old_incomplete = summarize(old)
        new_median, new_p95, new_incomplete = summarize(new)
        change = "—"
        if old_median and new_median is not None:
            change = f"{(new_median / old_median - 1) * 100:+.1f}%"
        delta = (
            new_median - old_median
            if old_median is not None and new_median is not None
            else None
        )
        noise = None
        assessment = "—"
        if repeat_groups is not None and old_median is not None:
            repeated_median, _, repeated_incomplete = summarize(
                repeat_groups.get(key, [])
            )
            if repeated_median is not None and not repeated_incomplete:
                noise = abs(repeated_median - old_median)
                if delta is not None:
                    assessment = (
                        "Inconclusive"
                        if abs(delta) <= noise
                        else "Exceeds repeat shift"
                    )
        if not complete:
            assessment = "Incomplete run"
        elif old_incomplete or new_incomplete or not old or not new:
            assessment = "Incomplete"
        rows.append(
            f"| {' | '.join(key)} | {display(old_median)} | {display(new_median)} | "
            f"{change} | {old_incomplete}/{len(old)} | {new_incomplete}/{len(new)} | "
            f"{display(old_p95)} | {display(new_p95)} | {display(delta)} | "
            f"{display(noise)} | {assessment} |"
        )
    return "\n".join(rows)


def compare(baseline: Path, candidate: Path, repeat: Path | None = None) -> str:
    sections = ["# Docking benchmark comparison"]
    directories = (
        (baseline, candidate) if repeat is None else (baseline, candidate, repeat)
    )
    manifests = [path / "manifest.json" for path in directories]
    if all(path.is_file() for path in manifests):
        before, after, *repeats = (json.loads(path.read_text()) for path in manifests)
        identity = (
            "host",
            "quick",
            "topic",
            "native_trials",
            "architecture",
            "os",
            "python",
            "harness_commit",
        )
        if any(before.get(key) != after.get(key) for key in identity):
            raise ValueError(
                "Runs use different hosts, harness revisions, or environments"
            )
        if any(sample != before for sample in repeats):
            raise ValueError(
                "Baseline repeat must measure the same revision and settings"
            )
        sections.append(
            f"Host **{before['host']}**. "
            f"Baseline `{before['docking_commit']}`, "
            f"candidate `{after['docking_commit']}`."
        )
    component_paths = [directory / "components.json" for directory in directories]
    if all(path.is_file() for path in component_paths):
        names = ["baseline.json", "candidate.json"]
        if repeat is not None:
            names.append("baseline-repeat.json")
        with tempfile.TemporaryDirectory(
            prefix="docking-benchmark-report-"
        ) as directory:
            for path, name in zip(component_paths, names, strict=True):
                shutil.copyfile(path, Path(directory) / name)
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pyperf",
                    "compare_to",
                    "--table",
                    "--table-format=md",
                    *names,
                ],
                cwd=directory,
                check=True,
                capture_output=True,
                text=True,
            )
            stability = subprocess.run(
                [sys.executable, "-m", "pyperf", "check", *names],
                cwd=directory,
                check=False,
                capture_output=True,
                text=True,
            )
        sections.extend(("## Component timings", result.stdout.strip()))
        sections.extend(
            (
                "## Component stability",
                "```text\n" + stability.stdout.strip() + "\n```",
            )
        )
    native_paths = [directory / "native.json" for directory in directories]
    if all(path.is_file() for path in native_paths):
        sections.append(
            compare_native(
                native_paths[0], native_paths[1], native_paths[2] if repeat else None
            )
        )
    if not (
        all(path.is_file() for path in component_paths)
        or all(path.is_file() for path in native_paths)
    ):
        raise ValueError("No matching benchmark artifacts in the two directories")
    return "\n\n".join(sections)
