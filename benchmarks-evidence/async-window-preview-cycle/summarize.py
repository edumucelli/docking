"""Summarize paired runs. Positive latency or CPU deltas mean slower."""

import argparse
import json
from operator import sub
from pathlib import Path
from statistics import median


def observations(trial):
    ready = trial["ready_ns"]
    installed = trial["installed_ns"]
    drawn = trial["drawn_ns"]
    visible = trial["visible_ns"]
    samples = trial["frame_samples_ns"]
    return {
        "first_thumbnail_ms": min(visible) / 1e6,
        "all_thumbnails_ms": trial["all_visible_ns"] / 1e6,
        "all_ready_ms": max(ready) / 1e6,
        "ready_to_install_ms": median(map(sub, installed, ready)) / 1e6,
        "ready_to_draw_ms": median(map(sub, drawn, ready)) / 1e6,
        "sample_gap_ms": median(map(sub, samples[1:], samples)) / 1e6,
        "capture_starts": trial["requests"],
        "cpu_percent_of_core": 100 * trial["hold_cpu_ns"] / trial["hold_elapsed_ns"],
    }


def arm(directory, pair, letter, windows):
    path = directory / f"pair-{pair}" / letter / str(windows) / "async-preview.json"
    data = json.loads(path.read_text())
    assert data["backend"] == "sway" and len(data["trials"]) == 3, path
    assert data["preview_service"] == "WaylandPreviewService", path
    assert all(row["windows"] == windows for row in data["trials"]), path
    return [observations(row) for row in data["trials"]]


def summarize(control, comparison, windows):
    control_deltas = {}
    comparison_deltas = {}
    ranges = {}
    for directory, deltas in (
        (control, control_deltas),
        (comparison, comparison_deltas),
    ):
        for pair in range(1, 5):
            a = arm(directory, pair, "a", windows)
            b = arm(directory, pair, "b", windows)
            if directory == comparison and pair % 2 == 0:
                a, b = b, a
            for key in a[0]:
                delta = median(row[key] for row in b) - median(row[key] for row in a)
                deltas.setdefault(key, []).append(delta)
                for name, rows in (
                    ("control" if directory == control else "baseline", a),
                    ("control" if directory == control else "candidate", b),
                ):
                    ranges.setdefault(key, {}).setdefault(name, []).extend(
                        row[key] for row in rows
                    )
    return {
        key: {
            "control_deltas": changes,
            "control_max_abs_delta": max(map(abs, changes)),
            "paired_deltas": comparison_deltas[key],
            "paired_median": median(comparison_deltas[key]),
            "baseline_first_median": median(comparison_deltas[key][::2]),
            "candidate_first_median": median(comparison_deltas[key][1::2]),
            "arm_medians": {
                name: median(values) for name, values in ranges[key].items()
            },
            "arm_ranges": {
                name: [min(values), max(values)] for name, values in ranges[key].items()
            },
        }
        for key, changes in control_deltas.items()
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path)
    parser.add_argument("comparison", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            {n: summarize(args.control, args.comparison, n) for n in (1, 4)}, indent=2
        )
    )
