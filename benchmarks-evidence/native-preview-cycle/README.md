# Native window preview latency, X11

## Hypothesis and decision criteria

A preview that fits its monitor workarea still queries both GTK scrollbar
sizes. Skipping those queries in the fitting case could reduce the time to
show a real thumbnail. Overflow continues through the existing sizing logic.

The primary endpoint is time from pointer entry to the first real thumbnail
on the first hover over the four-window group. The candidate must save at least
8 ms, the nominal capture polling interval, and exceed the largest absolute
same-revision pair delta for that endpoint on each host. Require repeatability
in both run orders. First popup pixels, repeat hover and the one-window group
are timing guards. A repeated increase exceeding 8 ms and local control
variation on a guard prevents promotion. Preserve correct group selection
during rapid hover, real thumbnail capture, minimized-window fallback,
and access to overflow cards.

These criteria were recorded before running the candidate comparison.

## Setup

The two reference hosts ran private X11 desktops with Metacity on 30 November
2026. The primary used Python 3.13.5 and the secondary used Python 3.14.4.
Each pair compares revisions on the same host. Both hosts used the same pinned
Docking tree and harness.

- Baseline Docking commit `73e7781c30ae734d9c1cd74ad2d4ceca16748ec2`
- Measurement harness `29633efa64dd58288d62adb00c2c80f32f49e5b2`
- Diagnostic Docking and harness `38be9da437680ddbd4eedc66d314cd0669ba4719`
- Candidate Docking commit `2aca00253bbdbe1c5be1fff79125bf83bf4d681e`

The [harness patch](harness.patch) and [candidate patch](candidate.patch) apply
independently to the pinned baseline. The [diagnostic patch](profiling.patch)
applies on top of the harness patch. The measured Docking and harness revisions
are recorded in the manifests.

Each trial launches one or four fixture windows through the dock item's
New Window action. It moves the pointer from outside the dock to that item,
observes the first changed popup pixels and the first native thumbnail marker
on the screen, moves the pointer away, verifies the marker disappears, and
hovers the same item again. The timer and capture path run in Docking. First
popup pixels and first native thumbnail pixels can be found in the same sample.
The source windows are 420 by 280 pixels. Larger windows and other compositor
backends have their own performance characteristics.

Each experiment uses four independent pairs per host and alternates baseline
and candidate order. Each run measures three trials per fixture and exposure.
The pairing summary compares run medians. Negative changes mean faster times
for the candidate. The diagnostic runs use six trials per fixture, each with
a first and repeat hover, and include measurement overhead.

From the harness checkout, use the native dependencies and private desktop
setup in the [benchmark guide](https://github.com/edumucelli/docking/blob/73e7781c30ae734d9c1cd74ad2d4ceca16748ec2/tools/benchmarks/README.md).

```sh
python -m tools.benchmarks experiment --topic previews --suite native --pairs 4 \
  --baseline "$baseline" --host "$host" --output "$output/control"
python -m tools.benchmarks experiment --topic previews --suite native --pairs 4 \
  --baseline "$baseline" --candidate "$candidate" --host "$host" \
  --output "$output/candidate"
```

From the diagnostic checkout, run its instrumented harness and Docking tree.

```sh
python -m tools.benchmarks run --topic previews --suite native --host "$host" \
  --output "$output/profile"
```

## Diagnostic profile

Median milliseconds per four-window preview, over the 12 openings on each
host. The capture, availability check and scaling rows sum work across the
four windows per opening before taking the median. These stages are included
in the GTK card build.

| Stage | Primary | Secondary |
| --- | ---: | ---: |
| X11 thumbnail readback | 4.33 | 4.09 |
| Check for black or unavailable content | 0.59 | 0.54 |
| Scale captured thumbnails | 5.85 | 4.54 |
| Construct the four GTK cards | 14.19 | 11.69 |
| Lay out the popup and prepare to show it | 8.10 | 6.65 |
| From requesting show to first GTK draw | 6.92 | 2.38 |
| From starting the popup build to first GTK draw | 28.40 | 20.54 |

The configured pointer dwell is 400 ms. On these instrumented runs the
median first thumbnail for the four-window group arrived at 467.8 ms on
primary and 450.3 ms on secondary. Repeat hover medians were 449.7 ms and
436.1 ms. The build checkpoints account for part of the time after the hover
delay. The screen observer, GTK frame scheduling and X11 compositing also
affect the externally visible measurement.

[Primary raw profile](profile/primary/native.json) ·
[Secondary raw profile](profile/secondary/native.json)

## Paired results

Values are milliseconds. The candidate columns give the median paired delta.
The control columns give the largest absolute same-revision pair delta.

| Hover to first native thumbnail | Primary candidate | Primary control spread | Secondary candidate | Secondary control spread |
| --- | ---: | ---: | ---: | ---: |
| One window, first hover | −2.38 | 6.35 | +14.01 | 14.70 |
| One window, repeat hover | +1.52 | 23.31 | −2.51 | 26.40 |
| Four windows, first hover | +0.34 | 14.60 | +3.43 | 31.67 |
| Four windows, repeat hover | −2.27 | 15.65 | +4.94 | 21.07 |

The popup and first real thumbnail were detected in the same sample on all
384 paired hover observations. The two measurements stay separate in the
raw reports, since this observer can distinguish them when they land in
different samples.

The paired experiments completed 32 native runs across both hosts, with 24
observations in each run. The exact four-window group was confirmed in
both diagnostic runs. The candidate passed 157 preview and hover tests,
including the real GTK overflow and reentry cases and the X11 minimized
window fallback test. The standalone compatibility smoke passed seven
tests. Ruff and the type check for the changed Python code passed.

The busy first-hover medians moved slightly slower on both hosts, within
their control spreads. The candidate remains experimental.

- [Primary control](control/primary/comparison.md) and [candidate](candidate/primary/comparison.md)
- [Secondary control](control/secondary/comparison.md) and [candidate](candidate/secondary/comparison.md)
