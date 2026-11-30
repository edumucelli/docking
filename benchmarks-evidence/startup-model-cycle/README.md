# X11 startup and dock-model construction

This experiment starts from `e8c2cd67f56371786091e69683c525c574332d26`.
Use the same harness revision and small and busy startup fixtures on both
reference hosts. Run four same-revision startup pairs per host, then time
the model constructor in isolated diagnostic runs. Control and candidate
timings use the uninstrumented runtime.

## Decision criteria

The primary outcome is time to a usable dock in the busy fixture with
Search enabled. For each fresh launch this is the later of first observed
dock icon pixels and a D-Bus response with the expected item count. For
each pair subtract the baseline run median from the candidate run median.
Use a practical minimum of 50 ms per host, as in the preceding startup
experiment. Require a gain larger than the largest absolute current
same-revision pair difference on each host and repeated improvement in
both orders. Inspect the paired uncertainty and collect further pairs
when results near the decision limit remain uncertain.

Inspect first pixels and D-Bus readiness separately, the small fixture
and Search-disabled startup, and shortcut-to-first-Search-result timing.
Use a first-use allowance of 33 ms and check the corresponding control
spread on each host. Confirm the initial pinned items and their order,
applet behavior, and clean shutdown. Additional performance candidates
need an observed, removable cost in the measured startup path.

## Repeated baseline

All eight A/A pairs completed, with 12 fresh launches per side. Each run
covered the small and busy layouts with Search enabled and disabled.
The later of the two readiness observations was usually D-Bus readiness.
Times below are milliseconds. Each A/A delta is the candidate-labeled
median minus the baseline-labeled median. Both labels point to the same
commit, and physical run order reverses on alternating pairs.

| Busy fixture, Search enabled | Primary | Secondary |
| --- | ---: | ---: |
| Median launch to usable dock across 24 launches | 1,134.22 | 1,213.32 |
| A/A usable-dock deltas | −68.36, −10.51, −17.04, +28.45 | −22.37, +90.14, −25.69, −43.95 |
| Largest absolute A/A usable-dock delta | 68.36 | 90.14 |
| Largest absolute A/A first-dock-pixels delta | 45.11 | 78.18 |
| Largest absolute A/A shortcut-to-first-result delta | 8.87 | 25.05 |

Maximum A/A variation was much smaller than in the earlier startup cycle.
It still exceeded the 50 ms practical minimum on both hosts. Secondary
60-second CPU pressure readouts at the start and end of the control batch
were 33.87% and 31.26%. The runs used the hosts under their observed load.

[Primary controls](control/primary/comparison.md) ·
[Secondary controls](control/secondary/comparison.md)

## Constructor profile

The earlier startup profile bracketed service setup together with model
construction. These checkpoints bracket `DockModel` itself and time nested
work inside it. All 144 instrumented launches completed. Each value below
is the median of six launches in the busy Search-enabled fixture. Times are
wall milliseconds unless the row specifies CPU. Child stages overlap their
parent stages.

| Constructor stage | Source primary | Source secondary | Precompiled primary | Precompiled secondary |
| --- | ---: | ---: | ---: | ---: |
| Model construction | 71.50 | 170.79 | 56.74 | 145.05 |
| Model construction CPU | 72.26 | 124.19 | 57.65 | 102.28 |
| All pinned applets | 54.67 | 85.85 | 39.15 | 61.70 |
| Applet catalog discovery, included in the first applet class load | 19.14 | 15.06 | 18.34 | 10.62 |
| Clock construction | 11.01 | 44.59 | 11.86 | 40.05 |
| Pinned applications, including icon resolution | 6.15 | 65.10 | 5.31 | 63.93 |
| Decode a previously seen icon path and size | 2.55 | 12.94 | 2.20 | 11.59 |
| Pinned folder | 10.59 | 17.22 | 12.14 | 15.64 |
| Read recent applications | 0.01 | 0.02 | 0.02 | 0.03 |

The initial, less detailed diagnostic measured constructor medians of
74.15 ms and 183.01 ms. The source and precompiled diagnostic batches ran
in that order on each host. They describe where time went in each setup.
The sequence is unsuitable for estimating an end-to-end bytecode speedup.
The fixtures have no populated recent-application history and reuse an
image path across several synthetic application pins.

Catalog discovery and repeated file decoding are the clearest removable
work. Both stages were smaller than the practical target and each host's
current end-to-end control variation. Clock construction produces the
initial applet icon. This profile supplies no evidence for removing that
work while preserving the first frame. This cycle ends with an advisory
baseline and profile.

[Primary source diagnostics](profile-detail/source/primary/native.json) ·
[Secondary source diagnostics](profile-detail/source/secondary/native.json) ·
[Primary precompiled diagnostics](profile-detail/precompiled/primary/native.json) ·
[Secondary precompiled diagnostics](profile-detail/precompiled/secondary/native.json)

## Reproduction

Use two isolated checkouts of the pinned baseline and the
[X11 benchmark dependencies](https://github.com/edumucelli/docking/blob/e8c2cd67f56371786091e69683c525c574332d26/tools/benchmarks/README.md).
Run one experiment at a time on each host and set the public host label,
interpreter, and output paths for that machine.

From the uninstrumented checkout, run the same-revision controls.

```sh
"$python" -m tools.benchmarks experiment --topic startup --suite native \
  --pairs 4 --host "$host" --baseline . --output "$output/control"
```

The [initial patch](model-profile.patch) reconstructs diagnostic revision
`682ef610142bdc93de3ff1913c81c057c5266be8`. The
[detailed patch](model-profile-detail.patch) reconstructs
`c183c2aace2e9c7e538b02ea6a08832337a5ce6a` directly from the same
baseline. Apply each patch to a fresh separate checkout and run the
diagnostic from that checkout. Compile the detailed checkout only after
its source run finishes.

```sh
"$python" -m tools.benchmarks run --topic startup --suite native \
  --host "$host" --output "$output/source"
"$python" -m compileall -q docking
"$python" -m tools.benchmarks run --topic startup --suite native \
  --host "$host" --output "$output/precompiled"
```

Calculate the paired usable-dock metric with [summarize.py](summarize.py)
and the detailed stage timings with [profile-summary.py](profile-summary.py).

## Third host replication

The third host ran the same startup controls and diagnostic revisions in
private X11 sessions. The median time to a usable dock was 1,223.59 ms and
the largest same-revision difference was 20.93 ms. The detailed model
constructor took 168.74 ms from source and 139.28 ms with precompiled
bytecode. [Third-host startup controls and diagnostics](../search-latency-cycle/third-host/startup-model/README.md)
