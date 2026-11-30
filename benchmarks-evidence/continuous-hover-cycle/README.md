# Continuous hover on a crowded dock

## Decision criteria

The primary endpoint is the longest gap between observed icon-bound changes
during the busy fixture's 60 Hz pointer sweep. Require a median reduction
of at least one input interval (16.7 ms) and more than the largest absolute
same-revision pair delta on each host. The improvement must recur in both run
orders. First visible motion, settling after the last input, the small
profile, and successful icon tracking are guards. Treat a repeatable increase
above the local control spread and one nominal 8 ms capture interval as a
regression in a timing guard. Preserve hover selection, the input region,
auto-hide, and drag behavior.

These criteria were recorded before the candidate runs.

## Hypothesis and setup

The baseline profiles found that Docking's 16 ms redraw timer contributes
more latency than dock geometry or Cairo drawing. The candidate queues
pointer-driven invalidations directly in GTK so it can coalesce them on
its frame clock. Timed redraws still drive animation and model updates.
[GTK frame clock](https://docs.gtk.org/gdk3/class.FrameClock.html) ·
[GDK invalidation](https://docs.gtk.org/gdk3/method.Window.invalidate_region.html)

Both reference hosts ran the private X11 harness with Metacity and the same
installed pyperf version, 2.10.0. The primary used Python 3.13.5 and the
secondary used Python 3.14.4. Each comparison stays on one host. The busy
fixture has 15 pinned items and the small fixture has five. The independent
XTest process sends 72 pointer inputs at a nominal 60 Hz. The observer tracks
the colored icon bounds from X11 root pixels and records actual input and
capture times. Capture spacing limits the timing resolution. The observed
times include compositor and scheduler effects.

- Docking baseline and uninstrumented harness `4b48b202547b7086dd6c3306a9ef386a0d37fdc2`
- Candidate Docking tree `d754725bcc2da3868eef358aa73178a10d3b1c7d`
- Instrumented baseline `2e27cbc17f74657c6e15a7de925dd227a499f50f`
- Instrumented candidate `5803a5b2a8d107cbb57d73087b7d3d183f8861b9`

The [candidate patch](candidate.patch) and the [profiling patch](profiling.patch)
apply independently to the pinned baseline. Apply both patches for the
instrumented candidate. The uninstrumented comparisons use four independent
pairs per experiment and host, alternating run order, with three fresh
trials per fixture per run. The reports compare each run's median. Negative
deltas mean faster times for the candidate.

From the baseline checkout, use the benchmark dependencies in the
[harness guide](https://github.com/edumucelli/docking/blob/4b48b202547b7086dd6c3306a9ef386a0d37fdc2/tools/benchmarks/README.md).

```sh
python -m tools.benchmarks experiment --topic hover --suite native --pairs 4 \
  --baseline "$baseline" --host "$host" --output "$output/control"
python -m tools.benchmarks experiment --topic hover --suite native --pairs 4 \
  --baseline "$baseline" --candidate "$candidate" --host "$host" \
  --output "$output/candidate"
```

Run the diagnostic command from each instrumented checkout. Each diagnostic
run has six trials per fixture. Timings from these runs include tracing
overhead. The callback profiles cover the pointer sweep and its settling
window.

```sh
python -m tools.benchmarks run --topic hover --suite native \
  --host "$host" --output "$output/profile"
```

## Baseline profile

The table reports the median event duration across six busy sweeps on each
host. GTK draw time includes Cairo. Input geometry ran inside the pointer
callback. The timer row matches each arm with its ensuing callback.

| Busy fixture stage | Primary, ms | Secondary, ms |
| --- | ---: | ---: |
| Geometry build | 0.55 | 0.49 |
| Pointer callback | 0.71 | 0.62 |
| Cairo draw | 2.66 | 1.95 |
| GTK draw callback | 2.85 | 2.10 |
| Wait from arming the redraw timer to its callback | 16.11 | 16.09 |

## Paired results

The candidate columns give the median paired delta in milliseconds. The
control columns give the largest absolute same-revision pair delta.

| Busy continuous hover | Primary candidate | Primary control spread | Secondary candidate | Secondary control spread |
| --- | ---: | ---: | ---: | ---: |
| Longest gap while moving | −17.77 | 10.48 | −6.18 | 17.85 |
| First tracked motion | −20.35 | 4.89 | −17.72 | 12.56 |
| Settle after the final input | −8.12 | 8.35 | −7.44 | 19.56 |

On the small fixture the longest-gap median moved by −24.60 ms on the
primary and −16.22 ms on the secondary. For the main busy fixture the
primary exceeded one input interval and its control spread. The secondary
median stayed within its control spread and was slower in one pair.
First motion arrived sooner in all eight busy candidate pairs across the
two hosts. The candidate remains experimental for reducing the longest
gap on a crowded dock.

[Primary control](control/primary/comparison.md) ·
[Primary candidate](candidate/primary/comparison.md) ·
[Secondary control](control/secondary/comparison.md) ·
[Secondary candidate](candidate/secondary/comparison.md)

## Draw work

The separate instrumented candidate runs measured the tradeoff in draw work.
The table gives the median per busy sweep, including the settling window.

| Callback work | Primary baseline | Primary candidate | Secondary baseline | Secondary candidate |
| --- | ---: | ---: | ---: | ---: |
| GTK draw callbacks | 97 | 144 | 91 | 138 |
| Sum of GTK draw callback time, ms | 305.6 | 561.3 | 210.0 | 418.6 |

Direct GTK invalidation increased the number of busy draw callbacks by about
48% and 52% on the two hosts. The sum of callback wall time increased as well.
Callback wall time includes scheduling effects and was collected separately
from the paired pixel timings.

[Primary raw profile](profile/primary/native.json) ·
[Primary candidate raw profile](profile-candidate/primary/native.json) ·
[Secondary raw profile](profile/secondary/native.json) ·
[Secondary candidate raw profile](profile-candidate/secondary/native.json)

## Verification

The paired experiments completed 32 native runs across both hosts, covering
192 continuous sweeps. All tracked icons were found. The separate diagnostic
runs covered 48 sweeps across the two trees and hosts.

Ruff and formatting passed for the changed files. The candidate passed
1,265 focused geometry, renderer, hover, input, and drag tests and seven
standalone Python compatibility tests. Local type checking reported the
same Cairo annotation diagnostic on the baseline and candidate.

In the first full candidate Metacity run, 12 of 13 cases passed and a
maximized fixture window overlapped the top-edge dock. The baseline and
the full candidate rerun each passed all 13 cases, including the top-edge
reservation, pointer interaction, hover zoom, and auto-hide.
