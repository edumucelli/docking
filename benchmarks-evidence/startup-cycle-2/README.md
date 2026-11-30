# Desktop startup and first-use Search, cycle 2

## Hypothesis and decision criteria

The dock constructs the Global Search GTK palette before the dock first
paints, even when Search is disabled. Deferring the palette import and
construction to its first use could shorten startup. The candidate keeps the
same controllers, providers, and shortcut registration on startup.

The primary endpoint is time from fresh process launch to first dock pixels in
the busy profile with Search enabled. The minimum worthwhile gain is 50 ms.
It must repeat on each reference host and in both run orders, and its median
paired improvement must exceed the largest absolute same-revision pair delta
for that endpoint on each host. The small profile and Search-disabled
startup show how widely the effect applies.

The guards are functional D-Bus readiness, process shutdown, and real shortcut
activation through the first visible Search result. Evaluate first-use focus
and result paint separately to locate any increase. Treat a repeated first-use
increase above both 33 ms and the host's same-revision spread as a regression.
An increase above 33 ms that the controls cannot resolve leaves the guard
uncertain. Preserve shortcut activation, result visibility, and clean shutdown.

The criteria above were recorded while the first candidate pair was running,
before reviewing any candidate measurements.

## Setup

All runs used fresh Docking processes in the isolated X11 harness with
Metacity on 30 November 2026. Primary used Python 3.13.5 and secondary used
Python 3.14.4. Both had four logical CPUs. Each comparison stays within the
same host. The two hosts are independent reference points.

The baseline and paired harness were both
`73e7781c30ae734d9c1cd74ad2d4ceca16748ec2`.
Each host ran four A/A control pairs and four candidate pairs with alternating
run order. Each side has three fresh trials per small or busy fixture for
each Search setting. Pair deltas compare run medians. Negative values mean the
candidate was faster. The native harness observes dock pixels and runs
`GetCount` on the dock-items D-Bus service. For first use it presses the real
X11 shortcut, waits for the palette to gain focus, types a seeded query,
and captures its fixture result on screen.

The paired measurements use the uninstrumented harness. The
[diagnostic patch](profiling.patch) records monotonic checkpoints in the
Docking process and Python's `-X importtime` output. It was run separately
for six trials per fixture and Search setting on each host. Its wall times
include the overhead of tracing. Import timings are cumulative, so nested
modules should be read as parts of their parent import.

The diagnostic revision was `a485791bcc69d96bf7c26a89e3ca951bf71642c5`.
The measured [candidate patch](search-palette.patch) was
`3b81e2e22702bfb93ddd1fe5e2b25fc78e92578f`. Both patches reconstruct the
measured trees when applied to the pinned baseline in fresh worktrees.

From the baseline checkout, run these commands on each reference machine.
Set the host label and output directory for that machine. Use the benchmark
dependencies and X11 setup in the [harness guide](https://github.com/edumucelli/docking/blob/73e7781c30ae734d9c1cd74ad2d4ceca16748ec2/tools/benchmarks/README.md).

```sh
python -m tools.benchmarks experiment --topic startup --suite native --pairs 4 \
  --baseline "$baseline" --host "$host" --output "$output/control"
python -m tools.benchmarks experiment --topic startup --suite native --pairs 4 \
  --baseline "$baseline" --candidate "$candidate" --host "$host" \
  --output "$output/palette"
```

From the instrumented checkout, run its diagnostic harness directly.

```sh
python -m tools.benchmarks run --topic startup --suite native \
  --host "$host" --output "$output/profile"
```

## Startup profile

Median milliseconds for the busy fixture with Search enabled, from six
diagnostic launches per host.

| Stage | Primary | Secondary |
| --- | ---: | ---: |
| Import dock application after display setup | 1,133.4 | 616.4 |
| Refresh application catalog | 24.2 | 19.4 |
| Construct dock model | 161.9 | 207.8 |
| Compose UI | 108.4 | 57.1 |
| First GTK draw since launcher entry | 1,727.6 | 1,143.0 |
| Cumulative Search controller import | 260.5 | 136.8 |
| Cumulative Search palette import | 62.6 | 30.7 |

The application import was the largest measured stage on both hosts. The
palette import is included in the Search controller's time, and the controller
import is included in the application import. This breakdown identifies where
work occurs. The paired runs measure the end-to-end effect of moving it.

[Primary raw profile](profile/primary/native.json) ·
[Secondary raw profile](profile/secondary/native.json) ·
[Primary control comparison](control/primary/comparison.md) ·
[Secondary control comparison](control/secondary/comparison.md)

## Candidate results

Four pairs per experiment and host. Each cell shows the median candidate
delta and the largest absolute same-revision pair delta for that metric.
All times are milliseconds.

| Busy fixture endpoint | Primary candidate | Primary control spread | Secondary candidate | Secondary control spread |
| --- | ---: | ---: | ---: | ---: |
| First dock pixels, Search enabled | −321.3 | 1,721.7 | +326.0 | 138.8 |
| D-Bus readiness, Search enabled | −284.1 | 1,778.7 | +357.2 | 240.0 |
| First dock pixels, Search disabled | −335.1 | 1,485.6 | +299.0 | 202.6 |
| Shortcut to palette focus | +18.8 | 11.7 | +52.7 | 22.6 |
| Query to first result pixels | +16.1 | 101.6 | +7.6 | 27.0 |
| Shortcut to first result pixels | +37.1 | 141.2 | +65.6 | 34.5 |

The busy startup and D-Bus results moved in opposite directions on the two
hosts in all four pairs. The primary also had higher CPU pressure during the
A/A controls. Its 321 ms startup improvement remained within that control
spread. The secondary exceeded its control spread in the slower direction.
The busy first-use endpoint on the secondary slowed in all four pairs by
50–76 ms. The palette took longer to gain focus on both hosts.

[Primary paired comparison](palette/primary/comparison.md) ·
[Secondary paired comparison](palette/secondary/comparison.md)

## Behavior checks and decision

All 32 paired native runs completed, with 48 observations per run. Both
diagnostic profiles completed and captured first GTK draw in all 48
instrumented launches. The candidate passed 519 focused Search, dock factory,
and menu tests with 5 skipped, including a passing real X11 shortcut helper
check. The standalone Python compatibility smoke reported 7 passed. Ruff lint
and formatting passed for the CI paths. The changed controller passed the
local type check. The full local type check produced the same 156 diagnostics
on the baseline and candidate. The four local Search snapshot cases missed
the reference images on both revisions with the same similarity scores to
five decimal places.

The candidate remains experimental. It missed the two-host startup criterion
and exceeded the first-use regression guard on the secondary host. The
patch, raw observations, and run manifests are retained here for comparison.
