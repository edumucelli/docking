"""Summarize folder-stack timing runs and their same-revision variation."""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import median


def observations(run):
    report = json.loads((run / "native.json").read_text())
    assert report["complete"], run
    rows = defaultdict(list)
    for row in report["observations"]:
        assert row["status"] == "ok", (run, row)
        rows[
            (
                row["profile"],
                row["workload"].removeprefix("folder_stack."),
                row["metric"],
            )
        ].append(row["value"])
    return rows


def nested(flat):
    result = {}
    for (profile, opening, metric), value in flat.items():
        result.setdefault(profile, {}).setdefault(opening, {})[metric] = value
    return result


def control_summary(directory):
    values = defaultdict(list)
    deltas = defaultdict(list)
    pairs = sorted(directory.glob("pair-*"))
    assert len(pairs) == 4
    for pair in pairs:
        a, b = [observations(pair / arm) for arm in ("baseline", "candidate")]
        assert a.keys() == b.keys() and len(a) == 8
        for key in a:
            assert len(a[key]) == len(b[key]) == 3
            values[key].extend(a[key] + b[key])
            deltas[key].append(median(b[key]) - median(a[key]))
    return nested(
        {
            key: {
                "median": median(samples),
                "samples": len(samples),
                "pair_deltas": deltas[key],
                "max_abs_control_delta": max(map(abs, deltas[key])),
            }
            for key, samples in values.items()
        }
    )


def phase_summary(directory):
    rows = observations(directory)
    assert all(len(samples) == 6 for samples in rows.values())
    return nested({key: median(samples) for key, samples in rows.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("controls", type=Path)
    parser.add_argument("profile", type=Path)
    parser.add_argument("cold_profile", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            {
                "controls": control_summary(args.controls),
                "profile": phase_summary(args.profile),
                "cold_profile": phase_summary(args.cold_profile),
            },
            indent=2,
        )
    )
