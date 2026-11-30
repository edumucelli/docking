"""Summarize model-construction wall and CPU time per fresh launch."""

import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

for arg in sys.argv[1:]:
    result = Path(arg)
    report = json.loads(result.read_text())
    assert report["complete"], result
    assert len(report["model_profiles"]) == 24, result
    busy = [
        trial
        for trial in report["model_profiles"]
        if (trial["profile"], trial["workload"]) == ("busy", "search")
    ]
    assert len(busy) == 6, result
    groups = defaultdict(list)
    for launch in busy:
        totals = defaultdict(lambda: [0, 0])
        for sample in launch["stages"]:
            measurement = totals[sample["stage"]]
            measurement[0] += sample["wall_ns"] / 1e6
            measurement[1] += sample["cpu_ns"] / 1e6
        for stage, times in totals.items():
            groups[stage].append(times)
    print(result)
    for stage, times in sorted(
        groups.items(), key=lambda group: -median(row[0] for row in group[1])
    ):
        assert len(times) == 6, (result, stage)
        wall, cpu = map(median, zip(*times, strict=True))
        print(f"{stage:36} wall {wall:7.2f}  cpu {cpu:7.2f}")
