"""Summarize query generations and provider wall time during paced typing."""

import json
import sys
from collections import defaultdict
from itertools import pairwise
from pathlib import Path
from statistics import median

for argument in sys.argv[1:]:
    root = Path(argument)
    print(root)
    observations = defaultdict(list)
    for report in sorted(root.glob("pair-*/*/native.json")):
        payload = json.loads(report.read_text())
        assert payload["complete"], report
        for trace in payload["search_traces"]:
            for burst in trace["bursts"]:
                start, end = burst["first_key_ns"], burst["end_ns"]
                events = [
                    event for event in trace["events"] if start <= event["at_ns"] <= end
                ]
                edits = [event for event in events if event["stage"] == "entry_edited"]
                generations = [
                    event["value"] for event in events if event["stage"] == "generation"
                ]
                assert [event["value"] for event in edits] == list(range(1, 13)), report
                assert generations and generations[-1] == 12, (report, generations)
                before = [
                    event for event in events if event["stage"] == "provider_start"
                ]
                after = [event for event in events if event["stage"] == "provider_done"]
                spans = []
                for a, b in zip(before, after, strict=True):
                    assert a["value"] == b["value"], report
                    spans.append((b["at_ns"] - a["at_ns"]) / 1e6)
                gaps = [
                    (b["at_ns"] - a["at_ns"]) / 1e6 for a, b in pairwise(edits)
                ]
                key = (trace["profile"], burst["interval_ms"], report.parent.name)
                observations[key].append(
                    (len(generations), sum(spans), max(spans), max(gaps))
                )
    for key, values in sorted(observations.items()):
        counts, total, longest, gaps = zip(*values, strict=True)
        print(
            f"{' '.join(map(str, key)):25} n={len(values)} "
            f"generations {list(counts)} provider sum {median(total):.2f} ms "
            f"longest provider {median(longest):.2f}/{max(longest):.2f} ms "
            f"largest edit gap {max(gaps):.2f} ms"
        )
