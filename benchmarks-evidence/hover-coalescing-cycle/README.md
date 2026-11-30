# First hover motion with coalesced redraws

This follow-up tests a new candidate against fresh controls. It focuses on
the first visible response after a pause, the improvement that repeated in
the [previous hover experiment](../continuous-hover-cycle/README.md).

## Decision criteria

The primary endpoint is elapsed time from the first XTest motion input
after a stationary pause to the first observed movement of the tracked icon
in the busy fixture. Require a median reduction of at least one 60 Hz input
interval (16.7 ms) and greater than the largest same-revision pair delta on
each host. The gain must recur in both run orders.

Use the longest visible update gap, settling after the last input, and the
small fixture as timing guards. A repeated regression exceeding both the
local control spread and 8 ms fails a timing guard. Preserve hover selection,
input regions, auto-hide, and drag behavior. In separate instrumented
paired runs, an increase in GTK draw count exceeding both 10% of the
baseline median and the local control spread fails the redraw guard.

The candidate requests one immediate invalidation when motion starts or
resumes after 50 ms of inactivity. Subsequent motion keeps the existing
coalescing timer. The criteria were recorded before the candidate runs.

## What the previous traces showed

Each invalidation usually produced two closely spaced GTK draws under the
private X11 compositor. The always-immediate candidate from the previous
round had a median of zero redraw timer callbacks per busy sweep on the
primary host and 1.5 on the secondary. Its draw counts rose because it
issued one invalidation per pointer event. The alternative in this round
uses a single immediate request after a pause.

## Setup

Both hosts ran the private X11 harness with Metacity and pyperf 2.10.0. The
busy fixture has 15 dock items. The tracked icon is observed from root
pixels while a separate process sends 72 pointer movements at a nominal
60 Hz. Each uninstrumented experiment uses four pairs per host and three
fresh trials per fixture per run. The instrumented draw-count checks also
use four pairs per host and use one trial per fixture per run. Both alternate
which revision runs first. Draw counts cover the sweep and its settling
window. The instrumented traces record callback wall time separately from
native end-to-end timing.

- Uninstrumented baseline and harness `4b48b202547b7086dd6c3306a9ef386a0d37fdc2`
- Uninstrumented candidate `fa5bcda4dc2694012c5042b33357eac3980b668a`
- Instrumented baseline and draw-count harness `2e27cbc17f74657c6e15a7de925dd227a499f50f`
- Instrumented candidate `2f472318839111f3b1ac00f58b8154814f0f017d`

Apply the [candidate patch](candidate.patch) to the pinned baseline. The
[profiling patch from the preceding round](../continuous-hover-cycle/profiling.patch)
produces the instrumented baseline. Apply the candidate patch to that
instrumented baseline to reproduce the draw-count candidate.

From the baseline checkout, with the
[benchmark dependencies](https://github.com/edumucelli/docking/blob/4b48b202547b7086dd6c3306a9ef386a0d37fdc2/tools/benchmarks/README.md)
installed, run the commands for each host.

```sh
python -m tools.benchmarks experiment --topic hover --suite native --pairs 4 \
  --baseline "$baseline" --host "$host" --output "$output/control"
python -m tools.benchmarks experiment --topic hover --suite native --pairs 4 \
  --baseline "$baseline" --candidate "$candidate" --host "$host" \
  --output "$output/candidate"
```

From the instrumented baseline checkout, run the draw-count comparisons.

```sh
python -m tools.benchmarks experiment --topic hover --suite native --quick --pairs 4 \
  --baseline "$profile" --host "$host" --output "$output/draw-control"
python -m tools.benchmarks experiment --topic hover --suite native --quick --pairs 4 \
  --baseline "$profile" --candidate "$profile_candidate" --host "$host" \
  --output "$output/draw-candidate"
```

## Independent confirmation

The first four primary pairs put the median first-motion gain 0.2 ms short
of the practical threshold. Four additional uninstrumented pairs on each
host were scheduled before inspecting any confirmation measurements. The
same practical target and host-specific controls apply. The assessment
reports both batches, their combined eight-pair median, and a paired
bootstrap interval for that median.

## Behavior checks

Ruff and formatting passed on the changed files. The candidate passed
1,265 geometry, rendering, input, drag, and hover tests, seven standalone
Python compatibility tests, and the real X11 interaction, zoom, and
auto-hide cases. Local type checking reported the same Cairo annotation
diagnostic on both revisions.

A short targeted test invocation overlapped one primary same-revision
run. Its paired first-motion delta was −0.31 ms. The primary control
spread used for comparison came from a different pair.

## Results and decision

The endpoint is the first visible motion after a pause. The table gives
candidate-minus-baseline medians in milliseconds for the busy fixture.
Negative values mean sooner. The parenthesized intervals are approximate
95% paired bootstrap intervals for the combined median, using 20,000
resamples of the eight pair deltas.

| Host | Same-revision spread | First four pairs | Confirmation pairs | Combined |
| --- | ---: | ---: | ---: | ---: |
| Primary | 5.08 | −16.50 | −20.74 | −19.92 (−21.89 to −13.69) |
| Secondary | 11.24 | −19.60 | −14.59 | −19.32 (−25.83 to −9.81) |

First motion was sooner in all eight pairs on each host. The primary
median gain was 21.42 ms when baseline ran first and 15.54 ms when
candidate ran first. The respective gains on secondary were 11.69 ms
and 22.60 ms. The size of the secondary gain was sensitive to order.
Both estimated intervals reach below the 16.7 ms practical gain even
though the combined estimates exceed it. Leaving out the largest
secondary gain still gives a median gain of 19.26 ms.

The remaining timing endpoints and the small profile showed no recurring
slowdown beyond their controls. The combined busy longest-gap deltas
were +0.02 ms on primary and −2.09 ms on secondary. Combined settling
deltas were −2.61 ms and −9.46 ms, both within the local controls.
The small-fixture first-motion medians improved by 16.93 ms on primary
and 11.53 ms on secondary.

| Busy draw work | Primary candidate delta | Primary control spread | Secondary candidate delta | Secondary control spread |
| --- | ---: | ---: | ---: | ---: |
| GTK draw callbacks | −9 | 30 | −8 | 26 |
| Sum of GTK callback wall time, ms | +52.82 | 132.09 | +8.76 | 152.80 |

All 288 uninstrumented sweeps and 64 instrumented sweeps completed
with successful icon tracking. This qualifies the candidate as a
first-motion improvement under the stated rule. Continuous hover
smoothness and draw work remain within the observed controls.

- Primary [same-revision controls](control/primary/comparison.md),
  [initial candidate](candidate/primary/comparison.md),
  [confirmation](confirmation/primary/comparison.md), and
  [draw pairs](draw-candidate/primary/experiment.json).
- Secondary [same-revision controls](control/secondary/comparison.md),
  [initial candidate](candidate/secondary/comparison.md),
  [confirmation](confirmation/secondary/comparison.md), and
  [draw pairs](draw-candidate/secondary/experiment.json).
- Instrumented [primary controls](draw-control/primary/experiment.json)
  and [secondary controls](draw-control/secondary/experiment.json).

## Third host replication

The third host reproduced an earlier first visible response in all eight
candidate pairs. Its median gain of 12.58 ms exceeded that host's 9.91 ms
control spread and fell below the original 16.7 ms practical target.
The draw-work and continuous-motion guards stayed within their controls.
[Third-host hover and draw comparisons](../search-latency-cycle/third-host/hover-coalescing/README.md)
