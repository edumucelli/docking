# Native asynchronous window preview latency on Wayland

Docking polls its asynchronous preview service every 100 ms while a popup is
open. This experiment measures the delay between a captured window image
entering the service cache, GTK installing and drawing it, and real thumbnail
pixels appearing in compositor output. The candidate delivers completed frames
from the standard Wayland image-copy capture service to the open popup. The
existing timer still schedules captures and retries.

## Setup

Both hosts used the same isolated Sway 1.12 container with wlroots 0.20.2,
Python 3.14.10, GTK 3.24.52, PyWayland 0.4.19 and Grim 1.5.0. Sway provided a
1280 × 720 headless output with the Pixman renderer. The primary host ran
Debian 13 on an Intel Core i7-4600U. The third reference host ran Ubuntu 26.04 on
an Intel Core i7-5600U. The pairs compare revisions within each host. Sway 1.12
adds individual-window capture. [Sway 1.12 release](https://github.com/swaywm/sway/releases/tag/1.12)

- Docking baseline `c3dcb25fae2ab396a224b425fe5c924ec052ddae`
- Probe revision `e6b3b4e71f6dead930376dea067566088939007d`
- Candidate `96dacd9cc55a9d1114836ab9c33a2970f4bb5a9b`
- Primary Docker image ID `sha256:a74354b236ec19962340478266a6540bcb381dc1856089fd2db3ede09ba40095`
- Third-host Docker image ID `sha256:e5be6cc2f6736fa3b60447cfebceee037139a202b9d512970531e1a140f74cc7`

The image was saved on the primary and loaded on the third host. Docker 27.5
and 29.4 reported distinct local IDs. The ordered uncompressed layer digests
matched, with SHA-256 `3bfb3471a3a941a45669b53fa481db2dd31c3675efe87ab60e3d68d1af30e74c`
for the compact layer-list JSON. Image configuration values matched after
normalizing empty and omitted Docker defaults.

The native lab starts the normal Docking application, real Wayland preview
service, GTK popup and one or four fixture windows. Each window paints a
unique color stripe near its top. The observer establishes that the markers
are absent in the bottom 320 pixels, then samples that band from an independent
process. Cache writes timestamp completion of capture and conversion. The
GTK checkpoint verifies the installed pixbuf is the real cached frame.
The output endpoint requires all requested markers in the same sample. Each
sample timestamp is an upper bound that includes the screenshot process
returning the captured frame. The raw data records the sampling intervals.

The clock starts immediately before opening the popup with the dock item's
anchor and an empty backend cache. Pointer dwell, physical display scanout
and warm-cache hover timing are outside this measurement. The probe checks
popup state and request activity after closing. The CPU metric is Docking
process CPU time during a 2.2-second open hold, expressed as a percentage of
one core. Each host runs four same-revision pairs and four alternating
baseline/candidate pairs. Each arm starts a fresh session with three openings
per window count. The decision uses the median of those openings per arm.
[Decision criteria recorded before the comparison](decision.md)

## Paired Sway results

Times are milliseconds. Baseline and candidate values are the medians of the
12 observations per revision and window count. The paired change is the median
of the four differences between arm medians. A negative change is faster.

| Host | Windows | Baseline | Candidate | Paired change | Largest control change |
| --- | ---: | ---: | ---: | ---: | ---: |
| Primary | 1 | 131.1 | 42.9 | −85.9 | 15.4 |
| Primary | 4 | 144.3 | 70.8 | −71.8 | 8.8 |
| Third | 1 | 133.1 | 43.4 | −96.2 | 15.9 |
| Third | 4 | 142.9 | 66.2 | −84.4 | 6.6 |

For four windows, installing a cached frame in GTK went from 83.5 to 0.25 ms
on primary and from 85.9 to 0.20 ms on the third host. The median time for the
backend to have all four images ready was about 30–37 ms across the two
revisions and hosts. Typical screenshot sample gaps ranged from 16 to 27 ms
across arms. The absolute four-window paired improvement exceeded the 33 ms
threshold and local controls in both run orders on each host.

Every trial made three capture requests per window across opening and the open
hold. Median paired changes in four-window CPU usage were +0.15 and +0.01
percentage points of one core, within the control spread on both hosts. All
runs passed the marker and popup-close checks. The patch also passed 183
preview tests, 61 real GTK visual tests and seven standalone compatibility
smoke tests on both Python 3.13 and 3.14.
[Primary raw data and summary](sway/primary) · [Third-host raw data and summary](sway/third)

## Phoc diagnostic

Bare isolated Phoc 0.46 captured real pixels through its opt-in thumbnail
protocol. In 24 openings per window count, the median wait between cache-ready
and GTK installation was 96.6 ms for one window and 90.6 ms for four windows.
The four-window median uses the per-opening median of the four card timings.
These exploratory results motivated testing event delivery. Phoc’s protocol
requires the private lab opt-in, so the paired comparison uses Sway’s standard
protocol. [Phoc diagnostic data](phoc/primary)

The earlier Canonical Hyprland 0.53.3 pilot selected the native backend and
advertised its export manager, but the fixture produced no real thumbnail.
Canonical’s installed Sway 1.11 and Niri 26.04 sessions lacked the standard
per-window capture source. The isolated Sway 1.12 image gave both hosts the
same supported capture path.

## Reproduction

Start with two checkouts at the baseline revision. Apply `harness.patch`
to both and `candidate.patch` to the candidate checkout. Apply `sway-image.patch`
to the baseline checkout to use the newer Sway image. The Debian base digest is
pinned. The build uses the Debian Forky package index available at build time.
The package manifest lists the exact versions from the image used here.
[Image manifest](sway-image-packages.txt)

```sh
docker build --target sway -t docking-preview-bench "$baseline/tests/visual/shared/linux"
bash run-pairs.sh control "$baseline" "$baseline" "$output/control" docking-preview-bench
bash run-pairs.sh comparison "$baseline" "$candidate" "$output/comparison" docking-preview-bench
python3 summarize.py "$output/control" "$output/comparison"
```

The Phoc diagnostic used the repository's pinned Debian image and the harness
with `phoc/probe-version.patch` applied on top. Build target `phoc` from the
unmodified Dockerfile and set `DOCKING_PHOC_PRIVATE_PREVIEWS=1` only in the
isolated Phoc lab. Run `native_services.sh phoc preview-latency` with
`LAB_PREVIEW_WINDOWS` set to `1` or `4` and `LAB_PREVIEW_TRIALS=3`.

## Merged verification

PR #605 merged as `92df2017061245ee52c56105ba280ab9914b023a`. The merge tree
matches the final tested PR head, and its Docking runtime matches the measured
candidate. On the primary host, a fresh Sway smoke run rendered real pixels for
one and four windows at 36.2 and 73.4 ms respectively. The smoke used one trial
per count. The paired results above remain the performance estimate.
[Merged PR #605](https://github.com/edumucelli/docking/pull/605) ·
[Exact-merge smoke data](sway/merged-smoke) ·
[Push workflow verification](../production/README.md#ci-on-merged-commits)
