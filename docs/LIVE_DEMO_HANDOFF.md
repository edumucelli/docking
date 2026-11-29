# Docking live preview handoff

Resume work on `perf/live-preview`. The goal is to make the real Docking
shelf fluid after the live preview is ready, including native applets, menus,
and pin dragging in Chrome and Firefox. Keep the GIF toggle and reduced-motion
desktop usable. The reported problems were lag during repeated interactions
and stiff motion or flicker during hover.

## Run the checkpoint

The regular preview uses r13. The handoff release contains the tested r13
guest disk, ordinary and accelerated snapshots, and the matching position
table. It also carries the isolated experiments and their timing data.
Download with the account that can access the draft release.

```sh
git clone --branch perf/live-preview https://github.com/edumucelli/docking.git
cd docking
npm --prefix website ci
checkpoint=$(mktemp -d)
gh release download live-preview-r13-handoff -R edumucelli/docking \
  --pattern 'docking-live-r13-runtime.tar' --pattern 'checkpoint.sha256' \
  --dir "$checkpoint"
(cd "$checkpoint" && sha256sum --check --ignore-missing checkpoint.sha256)
tar -xf "$checkpoint/docking-live-r13-runtime.tar"
npm --prefix website run dev
```

Open [Try Docking](http://127.0.0.1:8000/#try-docking) and select **Live demo**.
Check that `/live/asset.mjs` has `motionAvailable = true` and that the image
URL accepts byte ranges. The [build guide](../website/live/README.md) lists
the dependencies and commands to rebuild all four runtime files from source.
Use Node.js 24 for the site and capture scripts. The known build host is
Debian 13, with an ARM64 guest on a four-thread x86-64 machine.

## Current state

- Docking, GTK, and the desktop run inside the browser's Unkernel guest.
  TigerVNC handles native windows and input. Chrome paints Docking's shelf
  positions on a cropped Canvas layer, and Firefox animates the same positions
  using SVG. [Desktop connection](../website/live/desktop.mjs),
  [Shelf renderer](../website/live/shelf.mjs)
- The r13 Canvas uses 77% fewer backing pixels. Paired Firefox tests reached
  the final icon center 71–121 ms sooner at the median. The GTK redraw
  deadline cut the median from 22 callbacks to three after a Clock click.
  The Calendar still took about 650 ms to appear in that experiment.
  [r13 measurements](LIVE_DEMO_LATENCY_RESEARCH.md#drawing-only-the-browser-shelf-strip)
- The separate Broadway trial keeps the standard desktop and displays the real
  Clock Calendar on a second GTK display. The prepared trial measured a
  502 ms median for the first open and 186–231 ms for repeat closes in
  separate paired tests. Full-desktop Broadway and HTML icon layers had
  poor or inconsistent hover results. [Broadway measurements](LIVE_DEMO_LATENCY_RESEARCH.md#gtk-3-broadway-as-a-display-path)

## Resume popup tracing

Download and verify the optional research archive in the same directory,
then extract it from the checkout root.

```sh
gh release download live-preview-r13-handoff -R edumucelli/docking \
  --pattern 'docking-live-r13-research.tar' --dir "$checkpoint"
(cd "$checkpoint" && sha256sum --check --ignore-missing checkpoint.sha256)
tar -xf "$checkpoint/docking-live-r13-research.tar"
```

The r13 timing guest has four modes for the regular native popup path.
A native X11 check showed that positioning the Calendar before mapping
gives it its final coordinates on the first map. The same check observed
an initial origin of `(0, 0)` or the last position with the current helper.
Browser latency and the visible first frame still need measurement. Build
the standard site, then compare the four modes in one guest and reverse
their order in a fresh session.

```sh
npm --prefix website run build
node artifacts/live-work/popup-position/probe.mjs
DOCKING_REVERSE_MAP=1 node artifacts/live-work/popup-position/probe.mjs
```

The modes are standard, position before map, flush display after map, and
both. The probe prints each release-to-visible time and a final JSON
record with guest timing spans. The fixture uses `/usr/bin/google-chrome`
with the browser sandbox enabled. The same directory has the capture
recipe and the native position check. Validate a candidate in Chromium and
graphical Firefox, including changing anchors and an overlapping native
window, before applying it to the standard preview.

The research archive also restores the prepared Broadway trial. Run it
after building `website/dist` and open
[Clock Calendar trial](http://127.0.0.1:8186/#try-docking).

```sh
python3 artifacts/live-work/broadway/make-hybrid-site.py
node artifacts/live-work/broadway/serve-hybrid.mjs
```

## Verification to repeat after changes

```sh
npm --prefix website test
DOCKING_LIVE_EXPECT_SHELF=motion CHROME_PATH=/usr/bin/google-chrome \
  npm --prefix website run test:live
DOCKING_LIVE_EXPECT_SHELF=native CHROME_PATH=/usr/bin/google-chrome \
  npm --prefix website run test:live
```

The research archive includes Chrome tests for real pin reordering and
window overlap, and a graphical Firefox smoke test. Run the Firefox test
from the root of the checkout with `DOCKING_STANDARD_SITE=1`,
`DOCKING_BENCH_ORIGIN=http://127.0.0.1:8000`, `MATCH_CHROME=1`, and
`xvfb-run -a -s '-screen 0 1600x1200x24' .venv/bin/python artifacts/live-work/browser-paint/coalesced/firefox.py`.
The local native screenshot run reproduced the same 15 failures with
both versions of the redraw timer. Compare those baselines independently
of browser behavior. [Native and website test guidance](DEVELOPMENT.md)
