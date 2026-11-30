# Global Search typing to first results

The primary endpoint is from the burst of real X11 key events in the busy
fixture to the first visible matching application result. The baseline
runtime and uninstrumented harness are both
`e8c2cd67f56371786091e69683c525c574332d26`.

Four same-revision pairs per host establish observed variation. A useful
improvement saves at least 50 ms in the paired median on each host and
exceeds its largest absolute control spread. Improvement should repeat in
both run orders. Report all paired measurements and inspect uncertainty
before promoting a result close to the decision threshold.

Report first shortcut focus, total shortcut-to-results, the small layout,
and the existing GTK-only warm result drawing probe. Use separate traced
runs for the timing stages and the work done during a paced burst. Keep
query result and keyboard behavior correct, including composition and
programmatic query replacement. A burst of committed edits every 60 ms
should start one query generation after the final edit. Inspect slower
typing and provider expense before accepting a shorter coalescing window.

## Candidate

Keep the same search pipeline and schedule it after 90 ms without a
committed text edit. Use the GTK entry's immediate committed-text signal
to reset the timeout. Programmatic edits, hiding, and destruction cancel
pending work. The separate action filter keeps its existing behavior.

## Decision on the shorter delay

The busy first-result improvement repeated in all eight native comparisons.
The paired medians were 59.74 ms on primary and 44.90 ms on secondary, and
the largest same-revision changes were 9.38 and 9.23 ms. Secondary missed
the 50 ms criterion. All 441 applicable Search tests and seven standalone
smoke tests passed, with five Search tests skipped.

In the separate traced fixture with 320 additional matching applications,
the 60 ms typing burst started one generation on each revision and host.
At 120 ms between keys, the baseline still started one generation for a
12-character query. The candidate started 10–11 on primary and 9–10 on
secondary. Median total wall time within provider callbacks during that
burst increased from 51.81 to 679.77 ms on primary and from 24.70 to
708.29 ms on secondary. These callback measurements include publishing
results and updating GTK. They explain the late keystrokes in the trace.

The evidence rules out a shorter global delay for this workload. The
remaining Search experiment tests avoiding GTK work when providers finish
and leave the result list unchanged.

The third-host run later repeated the same trade-off. First-result latency
improved by 69.54 ms. At 120 ms between keys the provider workload rose from
one generation to ten and from 49.60 to 758.20 ms per burst. [Third-host delay and paced typing data](third-host/README.md#shorter-query-delay)

## Reusing result rows during one query

The broad native query measures total elapsed time within every GTK
snapshot update after a typed query. The busy screen is capped at 12
matching rows and the catalog includes 320 seeded applications. Require a
paired median saving of at least 25 ms and 25% on each host, farther than
its largest same-revision change, with savings in both run orders. This is
a different endpoint and candidate from the query-delay experiment.

Check external first-result pixels and final palette paint after provider
completion. A recurring slowdown exceeding both one 60 Hz frame and the
host's control spread fails the timing guard. Check the small catalog and
unchanged first-use fixture. Keep selection, row contents, provider status,
icon refresh and keyboard behavior. The isolated candidate should preserve
rows only when the same query generation publishes an identical result
list and selected identity.

### Results

All eight A/A pairs, eight A/B pairs, and four uninstrumented guard pairs
completed on the two X11 hosts. Medians in the table summarize the four
A/B pairs per host. Paired changes are calculated within each pair. The
percentage is the median of each pair's relative change.

| Busy broad-query metric | Primary baseline → candidate | Primary paired change | Secondary baseline → candidate | Secondary paired change |
| --- | ---: | ---: | ---: | ---: |
| Total GTK snapshot update time | 106.24 → 22.15 ms | −84.49 ms (−79.51%) | 111.27 → 26.39 ms | −84.74 ms (−76.25%) |
| Final keystroke to palette paint after all providers finished | 433.05 → 318.40 ms | −114.59 ms | 419.80 → 316.26 ms | −103.55 ms |
| Result rows constructed | 156 → 12 | −144 | 156 → 12 | −144 |
| Visible first matching result | 267.33 → 253.42 ms | −13.88 ms | 250.73 → 239.33 ms | −8.21 ms |

Total GTK update time improved in all eight pairs. The largest absolute
A/A changes were 3.65 and 5.12 ms, respectively. The median savings were
97.83 and 78.71 ms by primary run order, and 82.33 and 89.92 ms by
secondary run order. Time to the last paint improved in all eight pairs.
The busy first-result medians stayed within their control spreads. In the
small layout, first-result medians moved by +7.65 and +4.83 ms, within
their respective spreads. The GTK-only warm result probe had one primary
pair of +31.43 ms against a 28.89 ms control spread. The exact uninstrumented
candidate's two primary pairs were +0.89 and −3.80 ms in that probe.

The exact runtime candidate passed 438 Search tests with five skips and
all seven standalone compatibility smoke tests. Ruff lint and formatting
passed. A focused regression test failed on the baseline because it
replaced the selected GTK row after a provider's status-only update.
The candidate retains the selected row and updates status. Replacing a
result's title still replaces the row. The X11 fixture checked that the
final result list contained the expected application.

This qualifies for a focused runtime pull request. Both paint measurements
use the isolated X11 fixture. The broad-query measurements instrument
both sides and seed 320 additional matching applications. They describe
a large catalog query and its GTK update costs. The uninstrumented guard
pairs use the existing Search fixtures.

### Third host replication

Four new same-revision pairs and four candidate pairs ran on a third
machine with Ubuntu 26.04 and a Wayland login. Search ran in the same
isolated X11 harness used on the other hosts.

| Busy broad-query metric | Third baseline → candidate | Third paired change | Third control spread |
| --- | ---: | ---: | ---: |
| Total GTK snapshot update time | 103.87 → 26.75 ms | −77.69 ms (−74.79%) | 12.33 ms |
| Final keystroke to palette paint | 423.77 → 318.20 ms | −100.53 ms | 12.88 ms |
| Result rows constructed | 156 → 12 | −144 | 0 |
| Visible first matching result | 268.06 → 262.80 ms | −4.70 ms | 14.57 ms |

The GTK work and final-paint gains repeated in all 12 pairs across the
three hosts. Two additional uninstrumented pairs on the third machine
measured busy first-result changes of +14.15 ms and −1.53 ms. [Third-host setup and raw data](third-host/README.md)

### Reproduce

Use Docking's [native harness instructions](https://github.com/edumucelli/docking/blob/e8c2cd67f56371786091e69683c525c574332d26/tools/benchmarks/README.md).
Each experiment records the pinned harness and runtime revision in its
manifest. Apply the patches in separate checkouts. The patches are relative
to the indicated starting revisions.

| Patch | Starting revision | Measured revision |
| --- | --- | --- |
| [First-use probes](first-query-probe.patch) | `e8c2cd67` | `ec72ed62` |
| [Shorter delay](shorter-delay.patch) | `e8c2cd67` | `2ed5adc9` |
| [Paced typing fixture](paced-harness.patch) | `ec72ed62` | `c6085f65` |
| [Shorter delay with paced probes](paced-shorter-delay.patch) | `c6085f65` | `c045e7fd` |
| [Broad query fixture](broad-query-harness.patch) | `c6085f65` | `4f152cfb` |
| [Row reuse with broad-query probes](measured-reuse-result-rows.patch) | `4f152cfb` | `dc627495` |
| [Exact runtime and test patch](reuse-result-rows.patch) | `e8c2cd67` | `9f9f2669` |

Run the following from the corresponding harness checkout on each host.
Use `--baseline .` without a candidate for the A/A controls. The paced and
uninstrumented guard experiments use two pairs instead of four.

```sh
"$python" -m tools.benchmarks experiment --topic search --suite native \
  --pairs 4 --host "$host" --baseline . --candidate "$candidate" --output "$output"
```

Use `run --topic search --suite native` for the standalone first-use probes.
The published Search traces use nanoseconds relative to each launch's
first trace event. The offsets preserve event and burst durations. Use
[paced-summary.py](paced-summary.py) to summarize the traced typing bursts.

[Primary broad controls](rows-control/primary/comparison.md) ·
[Secondary broad controls](rows-control/secondary/comparison.md) ·
[Primary broad comparison](rows-comparison/primary/comparison.md) ·
[Secondary broad comparison](rows-comparison/secondary/comparison.md) ·
[Primary uninstrumented guard](rows-uninstrumented/primary/comparison.md) ·
[Secondary uninstrumented guard](rows-uninstrumented/secondary/comparison.md)
