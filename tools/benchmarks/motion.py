"""Drive a fixed-rate XTest sweep independently of the screen observer."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Sequence
from itertools import pairwise

RATE_HZ = 60
SWEEP_STEPS = 72
SETTLE_NS = 300_000_000
TRACKED_RGB = (206, 24, 173)
Box = tuple[int, int, int, int]
Sample = tuple[int, Box]
Input = tuple[int, int, int]


def motion_metrics(inputs: Sequence[Input], frames: Sequence[Sample]):
    """Measure visible movement during input and settling after input stops."""
    first, last = inputs[0][0], inputs[-1][0]
    resting = frames[0][1]
    changed = []
    for timestamp, box in frames:
        if first <= timestamp <= last and box != resting:
            changed.append(timestamp)
        resting = box
    gaps = [(right - left) / 1e6 for left, right in pairwise([first, *changed, last])]
    final_box = frames[-1][1]
    settled_at = frames[-1][0]
    for stamp, box in reversed(frames):
        if stamp < last or box != final_box:
            break
        settled_at = stamp
    settling = (
        (settled_at - last) / 1e6
        if frames[-1][0] - settled_at >= 2 * 1_000_000_000 // RATE_HZ
        else None
    )
    return {
        "first_tracked_motion": (changed[0] - first) / 1e6 if changed else None,
        "longest_gap_while_moving": max(gaps),
        "settle_after_input": settling,
    }


def main() -> None:
    from tests.visual.backends.x11.run import Pointer

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("left", type=int)
    parser.add_argument("right", type=int)
    parser.add_argument("y", type=int)
    args = parser.parse_args()
    pointer = Pointer()
    try:
        print("ready", flush=True)
        start = int(sys.stdin.readline())
        events = []
        for index in range(1, SWEEP_STEPS + 1):
            deadline = start + index * 1_000_000_000 // RATE_HZ
            remaining = deadline - time.perf_counter_ns()
            if remaining > 0:
                time.sleep(remaining / 1e9)
            x = round(args.left + (args.right - args.left) * index / SWEEP_STEPS)
            pointer.move(x, args.y)
            events.append((time.perf_counter_ns(), x, args.y))
        print(json.dumps(events))
    finally:
        pointer.close()


if __name__ == "__main__":
    main()
