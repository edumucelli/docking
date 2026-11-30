# Folder stack opening on X11

This rerun measures when a clicked folder stack reaches the screen, when its
first recognizable thumbnail appears, and where Docking spends work before
its first GTK draw. The earlier popup experiment timed a click while leaving
Docking in hover-to-open mode. Pointer movement could already start the stack
before the clock, so the earlier native folder-stack times cannot establish a
click-to-paint baseline. The new fixture pins click-to-open and verifies the
thumbnail is absent before each click and after moving away. The older
component listing experiment measures a separate cost.
[Earlier experiments](../desktop/README.md)

## Setup

All three hosts ran private Xvfb and Metacity sessions at 1280 × 800. The
observer measures changes in the X11 root-window popup region and samples on
an 8 ms sleep interval plus screenshot and pixel-matching time. Thumbnail
recognition requires at least 12 changed pixels within 12 intensity levels
per channel of the fixture color. With the normal animated entrance, the
measurement can therefore fall after the beginning of a thumbnail's fade-in.

- Docking `92df2017061245ee52c56105ba280ab9914b023a`
- Control harness `277b74e169dcafd244471673aee48d05c919863f`
- Diagnostic harness `0e7323a90592d3b39b262472add273300a716123`

The small fixture contains four synthetic 96 × 96 PNGs. The busy fixture
contains 32 and uses the existing busy dock profile. Each host runs four
same-revision pairs, with three first and three repeat openings per profile in
each arm. A fresh Docking process starts each first-opening trial. Normal
startup and pointer-driven prewarming remain enabled. The repeat opening
uses the same process after closing the popup.

The diagnostic takes six additional trials per profile under normal
prewarming. A second diagnostic keeps the small folder and increases the
busy one to 256 entries. It suspends app prewarming and uses a fresh Docking
process to leave its caches cold at the first click. File-system page cache
remains under normal OS control. That diagnostic is a different fixture and
cache condition from the 32-entry baseline. Its timings describe workload
cost under those conditions. They do not form a speedup comparison.

The GTK phases begin at the folder stack show handler. The X11 times begin
at the input action, in a different process. Phase durations are inclusive
where one stage calls another. For example, content construction includes
metadata enumeration and icon lookup, and GTK content building includes
layout. The instrumented runs keep their own visual timestamps.

## Click-to-visible baseline

The medians and largest absolute differences between same-revision arm medians
are in milliseconds. Each cell has 24 observations per host, folder size and
opening type. Across all three hosts the control contains 288 verified openings.

| Host | Entries | Opening | First popup change | First recognizable thumbnail | Largest thumbnail control difference |
| --- | ---: | --- | ---: | ---: | ---: |
| Primary | 4 | First | 45.4 | 114.9 | 16.6 |
| Primary | 4 | Repeat | 45.1 | 112.5 | 9.9 |
| Primary | 32 | First | 43.7 | 117.8 | 10.2 |
| Primary | 32 | Repeat | 41.4 | 117.8 | 13.7 |
| Secondary | 4 | First | 42.7 | 106.8 | 12.4 |
| Secondary | 4 | Repeat | 44.8 | 109.2 | 21.5 |
| Secondary | 32 | First | 42.1 | 109.1 | 22.6 |
| Secondary | 32 | Repeat | 41.5 | 113.3 | 11.3 |
| Third | 4 | First | 71.6 | 124.7 | 7.6 |
| Third | 4 | Repeat | 70.7 | 122.6 | 7.5 |
| Third | 32 | First | 59.0 | 118.6 | 19.4 |
| Third | 32 | Repeat | 70.5 | 120.7 | 11.2 |

## Phase measurements

Median milliseconds per instrumented opening. Each row represents six trials.

| Host | Fixture | Opening | Enumerate | Resolve icons | Build GTK content | First GTK draw | First recognizable thumbnail |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Primary | 32, prewarmed | First | 5.1 | 0 | 0.5 | 21.4 | 120.4 |
| Secondary | 32, prewarmed | First | 4.8 | 0 | 0.4 | 14.3 | 106.7 |
| Third | 32, prewarmed | First | 5.2 | 0 | 0.6 | 18.9 | 106.3 |
| Primary | 256, prewarm disabled | First | 45.0 | 4.5 | 3.8 | 69.8 | 162.5 |
| Secondary | 256, prewarm disabled | First | 37.4 | 13.0 | 5.1 | 64.0 | 156.3 |
| Third | 256, prewarm disabled | First | 44.6 | 14.1 | 4.2 | 73.4 | 162.9 |
| Primary | 256, prewarm disabled | Repeat | 34.9 | 0 | 1.6 | 43.9 | 154.2 |
| Secondary | 256, prewarm disabled | Repeat | 41.5 | 0 | 1.4 | 47.3 | 150.9 |
| Third | 256, prewarm disabled | Repeat | 50.3 | 0 | 1.7 | 58.6 | 150.1 |

Normal prewarming kept icon resolution out of the measured open handler.
With 32 entries, metadata enumeration took about 5 ms on the first opening,
and GTK drew well before the first recognizable thumbnail reached the X11
sample. The stack has a 140 ms GTK slide plus a 160 ms Cairo reveal with
staggered cards. The gap after the first GTK draw makes the entrance
animation the next hypothesis to isolate for ordinary stack openings.
[Stack implementation](https://github.com/edumucelli/docking/blob/92df2017061245ee52c56105ba280ab9914b023a/docking/ui/stack.py)

For 256 entries, metadata enumeration dominated the measured work inside the
show handler and repeated even when the icons were warm. The directory monitor
runs only while the stack is open, so the open path refreshes metadata while
retaining eligible icons. Any reuse experiment needs to verify that file
changes while the popup is closed appear on reopening.
[Folder controller](https://github.com/edumucelli/docking/blob/92df2017061245ee52c56105ba280ab9914b023a/docking/ui/folder/stack.py)

[Primary runs](primary) · [Secondary runs](secondary) · [Third-host runs](third)

## Reproduction

Use the native environment in the benchmark guide. Apply `controls.patch`
to a checkout at the pinned Docking revision to obtain the focused harness.
Apply `diagnostic.patch` on top in a separate checkout for the phase runs.
Keep the `--target` and `--baseline` checkout at the unmodified Docking
revision. The third host used the existing `ci` CLI label, shown as `third`
in the published data. [Benchmark guide](https://github.com/edumucelli/docking/blob/92df2017061245ee52c56105ba280ab9914b023a/tools/benchmarks/README.md)

```sh
python -m tools.benchmarks experiment --topic folder-stacks --suite native \
  --host "$host" --pairs 4 --baseline "$baseline" --output "$output/control"
```

From the diagnostic checkout, run both cache conditions.

```sh
python -m tools.benchmarks run --topic folder-stacks --suite native \
  --host "$host" --target "$baseline" --output "$output/profile"
DOCKING_BENCH_STACK_COLD=1 DOCKING_BENCH_STACK_FILES=256 \
  python -m tools.benchmarks run --topic folder-stacks --suite native \
  --host "$host" --target "$baseline" --output "$output/cold-profile"
python summarize.py "$output/control" "$output/profile" "$output/cold-profile"
```
