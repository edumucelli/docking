# Docking live preview handoff

Resume work on `perf/live-preview`. The goal is to make the real Docking
shelf fluid after the live preview is ready, including native applets, menus,
and pin dragging in Chrome and Firefox. Keep the GIF toggle and reduced-motion
desktop usable. The reported problems were lag during repeated interactions
and stiff motion or flicker during hover.

## Current release R95

R95 is the stopping point on `perf/live-preview`. Run it on Longitude at
port 8395 or use [localhost:8195](http://127.0.0.1:8195/#try-docking) from
Eduardo's forwarded workstation. [R93](http://127.0.0.1:8193/#try-docking)
remains available for comparison.

The accelerated guest prepares the real PCManFM Tour files tab at capture
and after a normal close. The folder view keeps PCManFM's live file monitor.
A request for a different directory discards that prepared tab and opens
normally. The released browser guest opened two new directories created
while the tab was hidden and handled a request for Tour notes. The
accelerated snapshot grew by about 640 KiB. Reduced motion uses the
existing stock desktop snapshot.

In the two packaged Chrome comparisons, warm opens took 1.24–1.37 s
in R95 and 1.67–1.72 s in R93. The median close was 60–65 ms slower.
The 19 website tests, Chrome in both display modes, graphical Firefox,
and native window coverage checks all passed.
[Paired timings](LIVE_DEMO_LATENCY_RESEARCH.md#comparing-the-packaged-r95-preview)

Tour files is a regular folder pin. Screenshot saves a native 960 × 540
PNG in **Tour files → Pictures**, where PCManFM can open it in the guest
viewer. The reduced-motion capture includes the dock. In accelerated mode,
the browser paints the dock separately from the captured guest desktop.
The GIF and Reset controls still discard the current guest.

### Restore R95

Fetch `perf/live-preview` and make sure the R93 base assets are available.
On Longitude, get both `artifacts/live-checkpoint/docking-live-r95-handoff.tar`
and `artifacts/live-checkpoint/docking-live-r95-motion.snapshot.gz`, together
with their `.sha256` files. The archive includes the exact Debian PCManFM
source and patch, the ARM64 binary, rebuild scripts, and browser data.
The website source is in Git. Generated VM assets are kept on Longitude.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint/docking-live-r95-handoff.tar.sha256"
sha256sum --check "$checkpoint/docking-live-r95-motion.snapshot.gz.sha256"
tar -xf "$checkpoint/docking-live-r95-handoff.tar"
old=artifacts/live/docking-2.35.0-aarch64-compact-r93.erofs
new=artifacts/live/docking-2.35.0-aarch64-compact-r95.erofs
for suffix in '' .snapshot.gz .motion.f32; do ln "$old$suffix" "$new$suffix"; done
ln "$checkpoint/docking-live-r95-motion.snapshot.gz" "$new.motion.snapshot.gz"
sha256sum --check "$checkpoint/r95-assets.sha256"
npm --prefix website test
node artifacts/live-work/popup-position/serve-r95-live.mjs
```

Use an ordinary file copy instead of `ln` if the assets cross filesystems.
For an offline checkout still at R93, apply `r95-from-r93.patch` from the
archive with `git apply --whitespace=error` before rebuilding. The verified
site already runs on Longitude from
`artifacts/live-work/r95-prepared-tour-stage/website/dist`. Set
`DOCKING_DIST` to that directory to reuse it on Longitude. The website
build instructions also cover building PCManFM and capturing a new image.
[Build instructions](../website/live/README.md)

### Work to resume

1. Trace ordinary accelerated Tour files clicks from browser button release
   through guest dispatch, Openbox window registration, the first RFB update,
   and the fully drawn folder. R94 put synchronous GTK show at 277–333 ms
   with a prepared tab. The paired end-to-end medians were 1.26–1.36 s.
   Instrument the remaining interval before changing the compositor or
   encoding. Keep the native window, real close, and live folder semantics.
2. Reproduce the stale hover thumbnail by closing the file manager with the
   pointer still over its pin. The R91 recording showed the thumbnail
   survive the native close. The pinned guest predates the Docking fix
   in `013d1fc8`. Backport its preview reconciliation or update the guest,
   then verify both last-window close and switching between several
   windows from the dock.
3. Repeat sustained hover and drag comparisons in Chrome and graphical
   Firefox while launching an app or opening native menus. Use the
   earlier R74 presenter timings as a control. Cover Clock, calendar,
   Dock menu, Add Applet, pin drag, and window overlap. Measure the
   reduced-motion desktop separately after ready.

## Candidates for native Docking

Test each patch independently against the native baseline with
the workflow in `docs/PERFORMANCE_WORKFLOW.md` on master.
The timing below comes from Docking running in the browser guest.

1. [Build Add Applet on selection](../website/live/lazy-applet-menu.patch).
   Dock-menu row construction fell from 150–157 ms to 26–27 ms in both
   run orders. Measure outer menu paint and the first Add Applet and
   category paints. Verify pointer and keyboard selection.
   [Menu measurements](LIVE_DEMO_LATENCY_RESEARCH.md#opening-native-menus-and-drawing-folder-stack-labels)
2. [Save pin order at drag end](../website/live/drag-save.patch).
   Median time spent saving during the gesture fell from 220 ms to
   0.2 ms in the guest. End-of-drag timing varied. Verify the visible and
   saved order after dropping, pressing Escape, dragging a pin off the
   dock, and dragging files into the dock.
   [Drag measurements](LIVE_DEMO_LATENCY_RESEARCH.md#pin-reordering-during-native-drag)
3. Reuse the resting geometry when there is no pointer. The isolated
   patch is in the native-candidates archive below. All 1,728 compared
   layout cases matched and the focused suite passed with 369 tests and
   7 skips. A related guest trial invoked the geometry builder fewer
   times. The standalone patch still needs native timings.
   [Geometry trial](LIVE_DEMO_LATENCY_RESEARCH.md#separating-layout-work-from-x11-drag-target-lookup)
4. [Cache Folder Stack label drawing](../website/live/stack-label-cache.patch).
   First draw fell from 82–113 ms to 30–31 ms in the guest. The
   raster cache in the demo assumes one display scale. Any native
   port needs to preserve HiDPI rendering and invalidate correctly
   when font settings change.

The independent patch files and these notes are in
`artifacts/live-checkpoint/docking-native-performance-candidates.tar`
on longitude. Check the patches against the current native baseline
before applying. Browser Canvas rendering, VNC updates and cursor
transport belong to the website preview.

The follow-up trace found repeated SVG publication inside a single
GTK paint. The confirmed savings apply to the website guest.
[Frame-clock measurements](LIVE_DEMO_LATENCY_RESEARCH.md#publishing-the-browser-shelf-once-per-gtk-paint)

## Run the R93 preview

Use port 8393 on Longitude or the forwarded
[localhost:8193](http://127.0.0.1:8193/#try-docking) link. R93 keeps the
normal file manager ready inside the accelerated guest. Two Chrome visit
orders measured warm Tour files clicks at 1.55–1.62 seconds, down from
6.49–6.74 seconds. The initial click fell from 7.82–7.92 to 2.61–2.65
seconds. The Chrome accelerated and reduced-motion checks, graphical
Firefox, and native window coverage checks passed. The accelerated
snapshot is 1.9 MiB larger. The reduced-motion snapshot is unchanged.
[Folder timings](LIVE_DEMO_LATENCY_RESEARCH.md#preparing-the-first-file-window-in-the-snapshot)

The newest release archive contains the R74 overlay, accelerated
snapshot, native executable and the exact source, checksums, and browser
measurements. Restore the R74 base first, then run these commands from
an R74 source checkout with enough disk space for the site build.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint/docking-live-r93-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r93-handoff.tar"
git apply --whitespace=error "$checkpoint/r93-from-r74.patch"
old=artifacts/live/docking-2.35.0-aarch64-compact-r74.erofs
new=artifacts/live/docking-2.35.0-aarch64-compact-r93.erofs
for suffix in '' .snapshot.gz .motion.f32; do ln "$old$suffix" "$new$suffix"; done
sha256sum --check "$checkpoint/r93-assets.sha256"
npm --prefix website test
node artifacts/live-work/popup-position/serve-r93-live.mjs
```

The browser-tested staged site on Longitude is
`artifacts/live-work/r93-prepared-file-stage/website/dist`. Use it as
`DOCKING_DIST` to serve the prebuilt site without copying disk images.
The mixed Chrome and Firefox smoke checks are in the release archive.

## Run the r74 preview

Use port 8389 on Longitude or the forwarded
[localhost:8174](http://127.0.0.1:8174/#try-docking) link. R74 coalesces
ordinary accelerated hover exports and runs the latest one at GTK
idle. GTK still handles all native input and drag interactions.
The [packaged timings](LIVE_DEMO_LATENCY_RESEARCH.md#comparing-the-packaged-r74-preview)
include Firefox gains in both native menus and the mixed Chrome results.

Restore R67, apply the overlay, and restore the R74 accelerated snapshot.
The EROFS, reduced-motion snapshot, and native pose table match R67.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint/docking-live-r74-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r74-handoff.tar"
git apply --whitespace=error "$checkpoint/r74-from-r67.patch"
old=artifacts/live/docking-2.35.0-aarch64-compact-r67.erofs
new=artifacts/live/docking-2.35.0-aarch64-compact-r74.erofs
for suffix in '' .snapshot.gz .motion.f32; do ln "$old$suffix" "$new$suffix"; done
sha256sum --check "$checkpoint/r74-assets.sha256"
npm --prefix website test
DOCKING_DIST=website/dist node artifacts/live-work/popup-position/serve-r74-live.mjs
```

## Run the r67 preview

Use port 8375 on Longitude or the forwarded
[localhost:8167](http://127.0.0.1:8167/#try-docking) link.
R67 lets GTK draw the native Dock background menu before starting
another browser shelf export. If a shelf draw was deferred, it is
queued once after the menu draws, closes, or hits its timeout.
The [swept-click measurements](LIVE_DEMO_LATENCY_RESEARCH.md#letting-the-dock-menu-paint-before-exporting-another-shelf-frame)
show which work overlapped and give the Chrome and Firefox results.

R67 keeps the R65 browser hover behavior and reuses the R62 EROFS,
reduced-motion snapshot, and exact native pose table. The clean
release passed both Chrome live modes, graphical Firefox, and the
real X11 overlapping-window test.

The Tour files folder opens directly in PCManFM. Click the Screenshot
applet to save a 960 × 540 guest PNG, then open Tour files → Pictures
and double-click the capture. Captures include the shelf in reduced
motion. Reset and switching to the GIF clear the guest filesystem.

Restore R65, then apply this overlay and restore the new accelerated
snapshot.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint/docking-live-r67-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r67-handoff.tar"
git apply --whitespace=error "$checkpoint/r67-from-r65.patch"
old=artifacts/live/docking-2.35.0-aarch64-compact-r62.erofs
new=artifacts/live/docking-2.35.0-aarch64-compact-r67.erofs
for suffix in '' .snapshot.gz .motion.f32; do ln "$old$suffix" "$new$suffix"; done
sha256sum --check "$checkpoint/r67-assets.sha256"
npm --prefix website test
DOCKING_DIST=website/dist node artifacts/live-work/popup-position/serve-r67-live.mjs
```

## Run the r65 preview

Use port 8370 on Longitude or the forwarded
[localhost:8165](http://127.0.0.1:8165/#try-docking) link. R65 keeps the
browser shelf following the local pointer when a delayed GTK frame
still has a valid shelf layout. It reuses the R62 guest image, both
snapshots, and native pose table with the same URLs. The release
patch only changes the browser shelf and changelog.

The [hover comparison](LIVE_DEMO_LATENCY_RESEARCH.md#keeping-hover-on-the-current-pointer-when-a-guest-frame-arrives-late)
captures the backward travel in R62 and shows how R65 holds the
native target in Chrome and Firefox. The clean release passed both
Chrome live modes, graphical Firefox and the native X11 overlap test.

Restore R62, then apply and build the R65 website.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint/docking-live-r65-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r65-handoff.tar"
git apply --whitespace=error "$checkpoint/r65-from-r62.patch"
sha256sum --check "$checkpoint/r62-assets.sha256"
npm --prefix website test
DOCKING_DIST=website/dist node artifacts/live-work/popup-position/serve-r65-live.mjs
```

## Run the r62 preview

Use port 8363 on Longitude or the forwarded
[localhost:8162](http://127.0.0.1:8162/#try-docking) link. R62 queues the
expensive fallback X11 coverage scan after ready GTK work while the
compositor supplies the browser's shelf mask. The fallback remains
synchronous when the compositor mask is lost. R62 reuses R57's EROFS,
reduced-motion snapshot, and exact native pose table. Chrome in both
modes and graphical Firefox passed the live interaction checks. The
focused guest check verified that refreshes coalesce and that fallback
recovery runs before the browser acknowledgment.

The [paired measurements](LIVE_DEMO_LATENCY_RESEARCH.md#yielding-x11-coverage-scans-to-native-menu-paint)
found that the native post-popup wait fell in all eight browser and
menu comparisons. The Firefox Clock result depended on visit order
for the complete release-to-visible interval.

Restore R57, then extract the R62 overlay and accelerated snapshot.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint/docking-live-r62-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r62-handoff.tar"
git apply --whitespace=error "$checkpoint/r62-from-r57.patch"
old=artifacts/live/docking-2.35.0-aarch64-compact-r57.erofs
new=artifacts/live/docking-2.35.0-aarch64-compact-r62.erofs
for suffix in '' .snapshot.gz .motion.f32; do ln "$old$suffix" "$new$suffix"; done
sha256sum --check "$checkpoint/r62-assets.sha256"
npm --prefix website test
```

## Run the r57 preview

Use port 8324 on Longitude or the forwarded
[localhost:8157](http://127.0.0.1:8157/#try-docking) link. In the accelerated
guest, pending tooltip construction yields while GTK has received a right
button press. Tooltips still appear on ordinary hover and after a context
menu closes. The R55 EROFS, reduced-motion snapshot, and native hover
geometry match byte for byte.

The [clean timing comparison](LIVE_DEMO_LATENCY_RESEARCH.md#clean-r57-tooltip-guard-in-chrome-and-firefox)
found faster median Clock menus in both browsers and visit orders after
a pointer sweep. The Dock results vary by browser and order.
For the remaining native wait, see the
[MapNotify write, receive, and paint trace](LIVE_DEMO_LATENCY_RESEARCH.md#following-mapnotify-from-the-x-server-to-gtk-paint-on-r57).

Restore R55, then apply the R57 overlay and restore the accelerated snapshot.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint/docking-live-r57-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r57-handoff.tar"
git apply --whitespace=error "$checkpoint/r57-from-r55.patch"
old=artifacts/live/docking-2.35.0-aarch64-compact-r55.erofs
new=artifacts/live/docking-2.35.0-aarch64-compact-r57.erofs
for suffix in '' .snapshot.gz .motion.f32; do ln "$old$suffix" "$new$suffix"; done
sha256sum --check "$checkpoint/r57-assets.sha256"
npm --prefix website test
```

## Run the r55 preview

Use port 8320 on Longitude or the forwarded
[localhost:8155](http://127.0.0.1:8155/#try-docking) link. R55 queues the
accelerated guest's routine Clock icon and tooltip refresh at GLib idle
priority. A due alarm still updates immediately. The pending idle source
is cancelled when the applet stops. The R54 guest image, reduced-motion
snapshot, and hover geometry are byte-for-byte identical.

See the [Clock and menu overlap comparison](LIVE_DEMO_LATENCY_RESEARCH.md#clock-refreshes-competing-with-the-first-native-menu-paint-on-r54)
for the measured Chrome and Firefox behavior. Those comparisons deliberately
put a refresh and a popup in the same GTK turn.

The [browser-to-TigerVNC trace](LIVE_DEMO_LATENCY_RESEARCH.md#following-the-release-packet-into-tigervnc-and-x11-on-r55)
matched the release packet in Chrome and Firefox. The
[native X11 write trace](LIVE_DEMO_LATENCY_RESEARCH.md#native-delivery-after-an-x11-socket-write-on-r55)
then reproduced queueing during pointer sweeps. Both archives use R55.
The [right-button tooltip experiment](LIVE_DEMO_LATENCY_RESEARCH.md#deferring-new-tooltip-work-while-the-context-button-is-held)
removes one measured source of input delay. The clean candidate is staged
under `artifacts/live-work/r57-tooltip-press-stage` on Longitude for the
separate packaged comparison.

Restore R54, then extract the R55 overlay and motion snapshot from the
checkpoint. Reuse the other R54 assets under the new version name.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint/docking-live-r55-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r55-handoff.tar"
git apply --whitespace=error "$checkpoint/r55-from-r54.patch"
old=artifacts/live/docking-2.35.0-aarch64-compact-r54.erofs
new=artifacts/live/docking-2.35.0-aarch64-compact-r55.erofs
for suffix in '' .snapshot.gz .motion.f32; do ln "$old$suffix" "$new$suffix"; done
sha256sum --check "$checkpoint/r55-assets.sha256"
npm --prefix website test
```

## Run the r54 preview

Tour files remains a plain folder pin and opens directly in PCManFM.
Click Screenshot to save a real 960 × 540 guest PNG, then open
Tour files → Pictures and double-click it to view the capture in GTK.
The viewer uses the guest's existing GTK and GdkPixbuf packages and only
launches when opening an image. Reset or switching to GIF clears captures
with the rest of the guest session. Reduced-motion captures also include
the guest-rendered shelf.

Use port 8314 on Longitude or the forwarded
[localhost:8154](http://127.0.0.1:8154/#try-docking) link. The native
hover geometry is byte-for-byte identical to R51. Both guest snapshots
were regenerated to register the PNG viewer in the ready session.

Restore R51, then run these commands from the checkout root.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint/docking-live-r54-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r54-handoff.tar"
git apply --whitespace=error "$checkpoint/r54-from-r51.patch"
sha256sum --check "$checkpoint/r54-assets.sha256"
npm --prefix website test
```

## Run the r51 preview

R51 exports the icon surface selected by the current frame. The same
compressed PNG format serves sprites and the SVG fallback. Extra artwork
still enters the image stream when a frame actually uses it. R51 reuses
R50's identical EROFS and reduced-motion snapshot. Its prepared pose
table matches R50 byte for byte.

Use port 8306 on Longitude or the forwarded
[localhost:8151](http://127.0.0.1:8151/#try-docking) link.
[Browser measurements](LIVE_DEMO_LATENCY_RESEARCH.md#exporting-only-the-shelf-icon-selected-by-each-frame)

The [native menu and VNC timing](LIVE_DEMO_LATENCY_RESEARCH.md#native-menu-position-and-grab-crossing-queries-on-r51)
and the captured experiments are in
`artifacts/live-checkpoint/docking-live-r52-native-menu-research.tar`
on Longitude. That archive uses the R51 guest image. The R52
names identify the research snapshots.

The [R53 comparison](LIVE_DEMO_LATENCY_RESEARCH.md#clean-packaged-reply-prefetch-comparison)
includes the packaged candidate, its source patch, and the native
Chrome action checks.

The [alternating-menu comparison](LIVE_DEMO_LATENCY_RESEARCH.md#dock-only-prefetch-under-alternating-menus)
uses a separate Dock-only research snapshot with the R53 EROFS.

Restore R50 first, then extract the R51 source diff and four guest
assets from the checkout root.

```sh
sha256sum --check "$checkpoint/docking-live-r51-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r51-handoff.tar"
git apply --whitespace=error "$checkpoint/r51-from-r50.patch"
sha256sum --check "$checkpoint/r51-assets.sha256"
npm --prefix website test
```

## Run the r50 preview

Tour files uses a direct-open pin. Its folder icon opens PCManFM on
click, and hover-to-open does not invoke Folder Stack for this pin.
The Screenshot applet saves a 960 × 540 PNG in the guest. Open Tour files
and then Pictures to find it. Captures include the guest-rendered dock
in the reduced-motion path.

On Longitude the preview uses port 8304 and forwards to
[localhost:8150](http://127.0.0.1:8150/#try-docking).

Restore r49 first, then extract the r50 source diff and four guest
assets from the checkout root.

```sh
sha256sum --check "$checkpoint/docking-live-r50-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r50-handoff.tar"
git apply --whitespace=error "$checkpoint/r50-from-r49.patch"
sha256sum --check "$checkpoint/r50-assets.sha256"
npm --prefix website test
```

Read the [Clock-menu tail investigation](LIVE_DEMO_LATENCY_RESEARCH.md#shelf-png-encoding-on-the-slowest-clock-menu-open)
for the guest encoding benchmark and trace archive.

## Run the r49 preview

R49 reuses the Clock context menu's 10×10 input-only GTK grab
window. The transfer window is unmapped when the menu closes.
The accelerated guest enables the code only around a Clock context
menu popup. The build gates the native shim on the installed GTK
and GDK binaries. The pose table matches r46 byte for byte.

On longitude, use port 8302 or the forwarded
[localhost:8149](http://127.0.0.1:8149/#try-docking) link.
[Packaged measurements](LIVE_DEMO_LATENCY_RESEARCH.md#comparing-the-packaged-clock-grab-window-reuse)

Restore r46 first, then extract this archive from the checkout root.
The archive carries the new C file, runtime source diff, and four
guest assets.

```sh
sha256sum --check "$checkpoint/docking-live-r49-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r49-handoff.tar"
git apply --whitespace=error "$checkpoint/r49-from-r46.patch"
sha256sum --check "$checkpoint/r49-assets.sha256"
npm --prefix website test
```

## Run the r46 preview

R46 keeps the r44 browser presenter and caches the six static analog
Clock layers by icon size in the r46 guest. The normal preview starts
with Show Seconds off. Both Chrome paths and graphical Firefox passed
the live preview checks. R46 is available on longitude at port 8296
and forwarded at [localhost:8146](http://127.0.0.1:8146/#try-docking).
[Clock render timings and browser stress test](LIVE_DEMO_LATENCY_RESEARCH.md#reusing-the-analog-clock-layers)

The [r46 native menu baseline](LIVE_DEMO_LATENCY_RESEARCH.md#timing-the-remaining-native-menu-latency-on-r46)
and [GTK paint-source timings](LIVE_DEMO_LATENCY_RESEARCH.md#when-gtk-creates-the-first-menu-paint-sources)
are in docking-live-r47-latency-research.tar. The archive includes both
Firefox presenter orders and the guest clock measurements.

The [X11 MapNotify trace](LIVE_DEMO_LATENCY_RESEARCH.md#the-native-menu-waits-for-its-x11-mapnotify)
matches the actual menu's first frame clock to its X11 event. The three
grab-window trials and the baseline are in
docking-live-r48-native-map-research.tar.

Restore r44 first. The r46 handoff adds its guest image, both snapshots,
the pose table, and the source delta.

```sh
sha256sum --check "$checkpoint/docking-live-r46-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r46-handoff.tar"
git apply --whitespace=error "$checkpoint/r46-from-r44.patch"
sha256sum --check "$checkpoint/r46-assets.sha256"
npm --prefix website test
```

## Run the r44 preview

R44 is the previous packaged preview. It uses the
r43 guest image and snapshots. On longitude it runs on port 8284,
forwarded on the original machine at
[localhost:8144](http://127.0.0.1:8144/#try-docking). The r43 baseline
is still available on port 8278 and localhost:8143.

Supported browsers present a complete shelf frame through the
low-latency Canvas context. The measured Chrome median for visible
motion after a pointer step fell by 16–22 ms across both orders.
The reordered 120 Hz sweeps showed similar update spacing and
lower estimated tracking lag. Firefox used its standard Canvas
path. Both browsers passed native behavior and coverage checks.
[Measured r44 behavior](LIVE_DEMO_LATENCY_RESEARCH.md#presenting-a-complete-shelf-frame-on-the-low-latency-canvas)
The [native Clock menu trace](LIVE_DEMO_LATENCY_RESEARCH.md#svg-processing-during-a-slow-native-clock-menu-open)
captured SVG processing during a roughly one-second outlier.

Restore the r43 source and guest assets first. The r44 handoff
includes the source overlay and test data.

```sh
sha256sum --check "$checkpoint/docking-live-r44-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r44-handoff.tar"
git apply --whitespace=error "$checkpoint/r44-from-r43.patch"
npm --prefix website test
```

## Run the r43 preview

R43 also uses the previous website presenter. The Tour files pin opens
directly in PCManFM. Click Screenshot to save a 960 × 540 PNG in the
guest. Open Tour files and select Pictures to find the file. With reduced
motion enabled, the guest draws the dock and captures it in the PNG.

The packaged build runs on longitude at port 8278, forwarded on the
original machine at [localhost:8143](http://127.0.0.1:8143/#try-docking).
Chrome verified the accelerated shelf and the reduced-motion desktop.
Graphical Firefox verified the folder, full-screen capture, and GIF switch.
The motion pose table matches r41 byte for byte. The EROFS image grew by
92 KiB. The added scrot binary links to libraries already in the r41 guest.

Restore r41 through its asset checksum step. Then extract this overlay
from artifacts/live-checkpoint on longitude. It includes the complete
r43 image, both snapshots, and the pose table.

```sh
sha256sum --check "$checkpoint/docking-live-r43-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r43-handoff.tar"
git apply --whitespace=error "$checkpoint/r43-from-r41.patch"
sha256sum --check "$checkpoint/r43-assets.sha256"
npm --prefix website test
```

R43 uses r41's shelf scheduling. R42's packaged Chrome Clock
results were slower in both run orders. Its source delta, snapshot,
and measurements remain available in docking-live-r42-experiment.tar.
[Latency measurements](LIVE_DEMO_LATENCY_RESEARCH.md#publishing-the-browser-shelf-once-per-gtk-paint)

## Run the r41 preview

R41 is the previous packaged baseline. The accelerated guest
retains native GTK rows for the Clock and Dock menus while their
options and actions match. The packaged build on longitude uses
port 8268, forwarded at [localhost:8141](http://127.0.0.1:8141/#try-docking)
on the original machine.

Restore r40 through its asset checksum step. Then extract the r41
overlay from `artifacts/live-checkpoint/` on longitude.

```sh
sha256sum --check "$checkpoint/docking-live-r41-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r41-handoff.tar"
git apply --whitespace=nowarn "$checkpoint/r41-from-r40.patch"
ln "$asset-r40.erofs" "$asset-r41.erofs"
ln "$asset-r40.erofs.snapshot.gz" "$asset-r41.erofs.snapshot.gz"
sha256sum --check "$checkpoint/r41-assets.sha256"
```

Run the npm steps from the base restore below. The timing experiments
are in `docking-live-r40-menu-research.tar`,
`docking-live-r41-input-research.tar`, and
`docking-live-r41-shelf-draw-research.tar`. The two r41 diagnostic
captures use the normal r41 checkout and the archived ARM64 helpers.
Set `DOCKING_TRACE_SITE=website/dist` for the browser probes after a
restore. The reports and raw samples are included.
[Native menu results](LIVE_DEMO_LATENCY_RESEARCH.md#retaining-the-native-context-menu-rows)

## Run the r40 preview

R40 keeps Folder Stack's layout when reopening unchanged content. On longitude the running
build uses port 8264. The original machine forwards
[localhost:8140](http://127.0.0.1:8140/#try-docking).

Restore r37 first, through its asset checksum step, then apply
this overlay from `artifacts/live-checkpoint/` on longitude.

```sh
sha256sum --check "$checkpoint/docking-live-r40-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r40-handoff.tar"
git apply --whitespace=nowarn "$checkpoint/r40-from-r37.patch"
ln "$asset-r37.erofs" "$asset-r40.erofs"
ln "$asset-r37.erofs.snapshot.gz" "$asset-r40.erofs.snapshot.gz"
sha256sum --check "$checkpoint/r40-assets.sha256"
```

The r37 npm commands below then build and serve r40. See
[Folder Stack timings and tests](LIVE_DEMO_LATENCY_RESEARCH.md#keeping-identical-folder-stack-layouts-between-opens).
For the independent hover sampler, build its small C helper on
the measurement host. The r40 archive includes the source and the
saved Chrome and Firefox samples.

```sh
sampler=artifacts/live-work/browser-paint/coalesced
cc -O2 -shared -fPIC "$sampler/icon-centroid.c" -o "$sampler/icon-centroid.so"
```

The full popup trace and comparison snapshot are in
`docking-live-r37-popup-research.tar`.

## Run the r37 preview

R37 adds threshold-driven
drag feedback, reuses decoded icon images, uses Canvas for Firefox
hover, and lets TigerVNC carry the real dragged icon as a native
cursor. Motion capture builds the cursor helper from the checked-in C
source. The native GTK dock still owns the drag and the saved order.

On longitude the running build is on port 8254. The local forward
on the original machine is
[http://127.0.0.1:8137/#try-docking](http://127.0.0.1:8137/#try-docking).
Use a fresh checkout at `f2f6665b` to restore the runtime and source.
Copy the archives and checksums from `artifacts/live-checkpoint/`
on longitude before running these commands.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint/docking-live-r25-runtime.tar.sha256"
sha256sum --check "$checkpoint/docking-live-r37-handoff.tar.sha256"
tar -xf "$checkpoint/docking-live-r25-runtime.tar"
tar -xf "$checkpoint/docking-live-r37-handoff.tar"
git apply --whitespace=nowarn "$checkpoint/r37-working-tree.patch"
asset=artifacts/live/docking-2.35.0-aarch64-compact
ln "$asset-r25.erofs" "$asset-r37.erofs"
ln "$asset-r25.erofs.snapshot.gz" "$asset-r37.erofs.snapshot.gz"
sha256sum --check "$checkpoint/r37-assets.sha256"
npm --prefix website ci
npm --prefix website test
npm --prefix website run dev
```

The `docking-live-r37-candidate.tar` archive is the smaller overlay
for an existing r36 restore. Apply `r37-from-r36.patch` and link the r36
disk and desktop snapshot under the r37 filenames. See the matching
asset checksums in both archives.

The mixed-session traces, Terminal and Files reorder tests, and
Calendar experiments are in `docking-live-r36-mixed-session.tar`
and `docking-live-calendar-preparation.tar`.
[Browser and Calendar results](LIVE_DEMO_LATENCY_RESEARCH.md#repeated-interaction-and-the-first-calendar-open)

## Run the r25 checkpoint

R25 defers duplicate X11 overlap reads during an internal pin drag
while the browser receives coverage from the synchronized desktop.
Losing that coverage fetches a fresh mask while the pointer is still
held. The disk, reduced-motion snapshot, and pose table match r24.

Start from a fresh checkout at `f2f6665b`. The archives and checksums
are in `artifacts/live-checkpoint/` on longitude.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint"/docking-live-r25-{runtime,research}.tar.sha256
tar -xf "$checkpoint/docking-live-r25-runtime.tar"
tar -xf "$checkpoint/docking-live-r25-research.tar"
sha256sum --check "$checkpoint/r25-assets.sha256"
git apply "$checkpoint/r25-working-tree.patch"
npm --prefix website ci
npm --prefix website run dev
```

The [r25 preview](http://127.0.0.1:8000/#try-docking) and
[archived r24 preview](http://127.0.0.1:8206/#try-docking) run on
longitude. The forced fallback drivers and the instrumented motion
snapshot are in `artifacts/live-work/frame-coverage-handoff/` in the
research archive.
[Coverage handoff and timing results](LIVE_DEMO_LATENCY_RESEARCH.md#switching-coverage-source-during-a-held-drag)

The optional extra archive `docking-live-r25-drag-followup.tar` in the same
directory contains the layout and X11 window experiments and an isolated
native geometry patch.
[Drag follow-up results](LIVE_DEMO_LATENCY_RESEARCH.md#separating-layout-work-from-x11-drag-target-lookup)

The optional r26 direct-redraw candidate uses the same r25 disk and native
snapshot. Its separate checkpoint is in docking-live-r26-candidate.tar.
[Direct-redraw results](LIVE_DEMO_LATENCY_RESEARCH.md#publishing-a-held-drag-frame-without-forcing-a-gdk-repaint)

The optional packaged r27 candidate and results are in
docking-live-r27-candidate.tar. On longitude it is served separately at
[the r27 preview](http://127.0.0.1:8223/#try-docking).
[Packaged r27 measurements](LIVE_DEMO_LATENCY_RESEARCH.md#packaged-cached-image-results)

The optional VNC cursor prototype is in docking-live-drag-cursor.tar.
It serves separately on longitude at
[the cursor preview](http://127.0.0.1:8226/#try-docking).
[Cursor experiment](LIVE_DEMO_LATENCY_RESEARCH.md#carrying-the-real-drag-image-in-the-vnc-cursor)

## Run the r28 candidate

R28 combines the real pin image in the VNC cursor, decoded image reuse
for the moving shelf, and warm geometry reuse when the pin order changes
without changing the slot layout. It is served separately at
[the r28 preview](http://127.0.0.1:8228/#try-docking) on longitude.

Restore r25 first, through the source patch step above. Then restore
the following files before running the npm commands.

```sh
sha256sum --check "$checkpoint/docking-live-r28-candidate.tar.sha256"
tar -xf "$checkpoint/docking-live-r28-candidate.tar"
git apply "$checkpoint/r28-from-r25.patch"
cp "$checkpoint/r28-guest/drag-cursor.so" website/live/guest-motion/
asset=artifacts/live/docking-2.35.0-aarch64-compact
ln "$asset-r25.erofs" "$asset-r28.erofs"
ln "$asset-r25.erofs.snapshot.gz" "$asset-r28.erofs.snapshot.gz"
sha256sum --check "$checkpoint/r28-assets.sha256"
```

The packaged drag traces, helper code, and held-drag browser checks
are in the candidate archive. The regular preview stays on r25 after
the packaged r28 sample missed one first-drag update before release.
The separate docking-live-r28-drag-research.tar archive carries the
diagnostic guest snapshots, traces, and scripts.
The optional docking-live-r28-drag-window.tar contains the transparent
window trial and the packaged Firefox cursor check.
[Packaged comparison](LIVE_DEMO_LATENCY_RESEARCH.md#packaged-r28-drag-behavior)

## Run the r29 drag drawing trial

The guest confirms the native drag and sends the resting slot centers.
The browser uses the existing native pose table and moves the actual
icon images as the pointer moves. GTK still accepts inputs, reorders
the real pins, handles cancellation, and saves the resulting order.

The trial serves separately on longitude at [port 8232](http://127.0.0.1:8232/#try-docking).
The same guest can be tested with [local drag drawing disabled](http://127.0.0.1:8232/?localDrag=0#try-docking).
The regular preview continues to serve r25.

Restore r28 through its source patch and checksum steps before restoring
the r29 archive. The two disk and reduced-motion files match r28.

```sh
sha256sum --check "$checkpoint/docking-live-r29-candidate.tar.sha256"
tar -xf "$checkpoint/docking-live-r29-candidate.tar"
git apply "$checkpoint/r29-from-r28.patch"
ln "$asset-r28.erofs" "$asset-r29.erofs"
ln "$asset-r28.erofs.snapshot.gz" "$asset-r29.erofs.snapshot.gz"
sha256sum --check "$checkpoint/r29-assets.sha256"
```

[Local drag drawing results](LIVE_DEMO_LATENCY_RESEARCH.md#drawing-the-shelf-during-a-confirmed-gtk-drag)

## Run the r31 drag preview

R31 asks GTK to draw its first layout at drag-begin and keeps the last
local destination visible while GTK completes the same drop. It serves
separately on longitude at [port 8236](http://127.0.0.1:8236/#try-docking).
Use [the guest drawing](http://127.0.0.1:8236/?localDrag=0#try-docking)
to compare behavior on the same GTK guest.

Restore the exact r29 source and runtime first, then restore the r31
source overlay and accelerated guest.

```sh
sha256sum --check "$checkpoint/docking-live-r31-candidate.tar.sha256"
tar -xf "$checkpoint/docking-live-r31-candidate.tar"
git apply "$checkpoint/r31-from-r29.patch"
ln "$asset-r29.erofs" "$asset-r31.erofs"
ln "$asset-r29.erofs.snapshot.gz" "$asset-r31.erofs.snapshot.gz"
sha256sum --check "$checkpoint/r31-assets.sha256"
```

[First layout and release measurements](LIVE_DEMO_LATENCY_RESEARCH.md#drawing-the-first-layout-at-native-drag-begin)

## Run the r32 confirmation trial

This candidate serves separately on longitude at [port 8240](http://127.0.0.1:8240/#try-docking).
Use [the same guest waiting for the full layout](http://127.0.0.1:8240/?earlySignal=0#try-docking)
for comparison. The standalone archive contains the accelerated guest
and the source overlay against r31.

```sh
sha256sum --check "$checkpoint/docking-live-r32-candidate.tar.sha256"
tar -xf "$checkpoint/docking-live-r32-candidate.tar"
git apply "$checkpoint/r32-from-r31.patch"
ln "$asset-r31.erofs" "$asset-r32.erofs"
ln "$asset-r31.erofs.snapshot.gz" "$asset-r32.erofs.snapshot.gz"
sha256sum --check "$checkpoint/r32-assets.sha256"
```

[Early confirmation measurements](LIVE_DEMO_LATENCY_RESEARCH.md#sending-the-native-drag-confirmation-ahead-of-the-first-picture)

## Run the r35 Canvas and press trial

This candidate serves separately on longitude at [port 8246](http://127.0.0.1:8246/#try-docking).
Use the query options ffCanvas=0 or pressPreview=0 to compare the
earlier Firefox renderer or wait for GTK drag-begin in the same guest.
Restore the verified r32 source and runtime before applying the r35
overlay.

```sh
sha256sum --check "$checkpoint/docking-live-r35-candidate.tar.sha256"
tar -xf "$checkpoint/docking-live-r35-candidate.tar"
git apply "$checkpoint/r35-from-r32.patch"
ln "$asset-r32.erofs" "$asset-r35.erofs"
ln "$asset-r32.erofs.snapshot.gz" "$asset-r35.erofs.snapshot.gz"
sha256sum --check "$checkpoint/r35-assets.sha256"
```

[Press preview and Firefox renderer measurements](LIVE_DEMO_LATENCY_RESEARCH.md#checking-the-source-pin-at-gtk-button-press)

## Run the r36 rendered-layout trial

This candidate serves at [port 8250 on longitude](http://127.0.0.1:8250/#try-docking).
It validates the current pin order and rendered shelf bounds while
the browser is between hover poses. Restore the exact r35 source
and runtime before applying its separate patch.

```sh
sha256sum --check "$checkpoint/docking-live-r36-candidate.tar.sha256"
tar -xf "$checkpoint/docking-live-r36-candidate.tar"
git apply "$checkpoint/r36-from-r35.patch"
ln "$asset-r35.erofs" "$asset-r36.erofs"
ln "$asset-r35.erofs.snapshot.gz" "$asset-r36.erofs.snapshot.gz"
sha256sum --check "$checkpoint/r36-assets.sha256"
```

[Rendered-layout and cursor handoff measurements](LIVE_DEMO_LATENCY_RESEARCH.md#keeping-the-decoded-layout-eligible-during-hover-animation)

## Run the archived r24 checkpoint

R24 prepares the accelerated shelf geometry with the new cursor
position before an internal GTK reorder notifies the model listeners.
The warm motion snapshot reuses the r23 disk, native snapshot, and
pose table.

Start from a fresh checkout at `f2f6665b`. The archives and checksums
are in `artifacts/live-checkpoint/` on longitude.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint"/docking-live-r24-{runtime,research}.tar.sha256
tar -xf "$checkpoint/docking-live-r24-runtime.tar"
tar -xf "$checkpoint/docking-live-r24-research.tar"
sha256sum --check "$checkpoint/r24-assets.sha256"
git apply "$checkpoint/r24-working-tree.patch"
npm --prefix website ci
npm --prefix website run dev
```

The [archived r24 preview](http://127.0.0.1:8206/#try-docking) and
[archived r23 preview](http://127.0.0.1:8205/#try-docking) run on
longitude. The paired Chrome probes and diagnostic r23 snapshots
are in `artifacts/live-work/drag-feedback` in the research archive.
[Native timing and the geometry change](LIVE_DEMO_LATENCY_RESEARCH.md#reusing-geometry-during-a-pin-reorder)

## Run the archived r23 checkpoint

R23 moves shelf coverage into the same framebuffer update as native
window pixels. The compositor sends a marker when its coverage
changes, and the browser keeps the original 960×540 viewport.
The [archived r23 preview](http://127.0.0.1:8205/#try-docking) and
[archived r22 preview](http://127.0.0.1:8204/#try-docking) are served
on longitude.

Start from a fresh checkout at `f2f6665b`. The archives and checksums
are in `artifacts/live-checkpoint/` on longitude.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint"/docking-live-r23-{runtime,research}.tar.sha256
tar -xf "$checkpoint/docking-live-r23-runtime.tar"
tar -xf "$checkpoint/docking-live-r23-research.tar"
sha256sum --check "$checkpoint/r23-assets.sha256"
git apply "$checkpoint/r23-working-tree.patch"
npm --prefix website ci
npm --prefix website run dev
```

The r23 research archive includes the real-window Chrome and Firefox
drivers, both sweep traces and the sustained hover and reorder data.
The host x86-64 transport proof keeps its fixture and runner under
`artifacts/live-work/rfb-cover-steady`. The r22 prototype remains in
the separate frame coverage research archive.
[Frame coverage measurements](LIVE_DEMO_LATENCY_RESEARCH.md#sending-coverage-only-when-the-composed-stack-changes)

## Run the archived r22 checkpoint

R22 updates live shelf coverage from X11 window-move events when the
stacking order and dock geometry are already known. This saves repeated
X11 queries on GTK's main loop during native dragging. The same guest
disk and GTK reduced-motion snapshot carry over from r21.

On longitude the archives and checksums are in
`artifacts/live-checkpoint/`. Start from a fresh checkout at `f2f6665b`.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint"/docking-live-r22-{runtime,research}.tar.sha256
tar -xf "$checkpoint/docking-live-r22-runtime.tar"
tar -xf "$checkpoint/docking-live-r22-research.tar"
sha256sum --check "$checkpoint/r22-assets.sha256"
git apply "$checkpoint/r22-working-tree.patch"
npm --prefix website ci
npm --prefix website run build
npm --prefix website run dev
```

The [archived r22 preview](http://127.0.0.1:8204/#try-docking) and
[archived r21 preview](http://127.0.0.1:8203/#try-docking) run on
longitude. The diagnostic snapshot in the research archive reproduces
the paired trace against the same EROFS disk.

```sh
lab=artifacts/live-work/popup-position
xvfb-run -a /usr/bin/python3 "$lab/check-r22-coverage-configure.py"
DOCKING_TRACE_SITE=website/dist \
DOCKING_DRAG_SNAPSHOT="$lab/r21-coverage-configure.snapshot.gz" \
DOCKING_DRAG_MODES=standard,incremental,incremental,standard \
DOCKING_DRAG_CYCLES=2 node "$lab/probe-r22-coverage-latency.mjs" > "$lab/r22-drag.log"
python3 "$lab/report-r22-coverage-time.py" "$lab/r22-drag.log"
python3 "$lab/report-r19-drag-pace.py" "$lab/r22-drag.log"
```

Use the Chrome and graphical Firefox screenshot drivers in the archive
with `serve-overlap-check.mjs` pointed at the built site. It binds only
to loopback port 8208 and exposes native window movement to the harness.

### Frame-synchronized coverage experiment

The separate research archive `docking-live-frame-cover-research.tar`
contains the compositor patch, ARM64 snapshot, browser integration,
and control and candidate results. It reuses the r22 disk and native
snapshot. Restore the r22 checkpoint and build the site before running
the experiment. Work in a fresh stage to keep r22 available.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint/docking-live-frame-cover-research.tar.sha256"
tar -xf "$checkpoint/docking-live-frame-cover-research.tar"
lab=artifacts/live-work/rfb-coverage
cp -a website/dist "$lab/guest-site"
python3 "$lab/stage-marker.py" "$lab/guest-site"
DOCKING_TRACE_SITE="$lab/guest-site" DOCKING_OVERLAP_PORT=8214 \
  node artifacts/live-work/popup-position/serve-overlap-check.mjs
```

In a separate shell, run `"$lab/check-guest-sweep.mjs"` with Node
and set `DOCKING_BENCH_ORIGIN=http://127.0.0.1:8214`. The query
`DOCKING_SWEEP_QUERY='?syncCover=1'` selects coverage from the VNC
frame. Omitting it uses the r22 mask stream with the same compositor.
The injected overlap driver is intended for the local test server.
For manual comparison, run `node "$lab/serve-marker.mjs"` and open the
[separate candidate](http://127.0.0.1:8215/?syncCover=1#try-docking).
[Frame coverage results](LIVE_DEMO_LATENCY_RESEARCH.md#carrying-shelf-coverage-with-the-composed-desktop)

## Native changes for upstream

The preview guest carries patches for the pinned Docking package under
`website/live/`. Review each against current master and measure it
on the native desktop under the relevant backends.

| Candidate | Measurement in the preview guest |
| --- | --- |
| [Build Add Applet submenus on selection](../website/live/lazy-applet-menu.patch) | Median menu row construction fell from 150–157 ms to 26–27 ms. |
| [Cache rendered Folder Stack labels](../website/live/stack-label-cache.patch) | Median first draw fell from 82–113 ms to 30–31 ms. Check the cache against native scale and font changes. |
| [Save reordered pins at drag-end](../website/live/drag-save.patch) | Median time in saves during drag fell from 220 ms to 0.2 ms. The drag-end save and cancellation behavior need native coverage. |
| [Reuse realized GTK menu windows](../website/live/context-menu-reuse.patch) | Median XCB replies fell from 96 to 68. Verify grabs, keyboard dismissal, and fresh row state across native display backends. |

The standalone `artifacts/live-checkpoint/r19-native-drag.patch` also
updates the test fixtures. It passed 101 focused tests, three Behave
drag scenarios, the separate no-GI smoke suite, Ruff and type checking
in an isolated master checkout at `013d1fc`. For tray polling, compare
the guest and desktop profiles before prioritizing reuse of the libX11
binding. [Tray polling traces](LIVE_DEMO_LATENCY_RESEARCH.md#removing-repeated-x11-library-discovery-from-tray-polling)

Start with the animation deadline and lazy applet menu, then measure
the reservation and geometry changes on a native session. The deadline
has a standalone patch with its existing regression tests at
`artifacts/live-checkpoint/upstream-click-redraw-deadline.patch`
on longitude. All four patches above apply individually to longitude's
`master` at `013d1fc8`.

R28's geometry results give a separate lead for upstream. Profile
whether the native drag path recalculates the same slot geometry
after a reorder, then evaluate sharing that calculation with input
and draw. Include wide applets, active insertion, vertical docks,
RTL, and scale changes in the native comparison. The guest trial
uses a table precomputed for one fixed demo layout.
[Geometry trial](LIVE_DEMO_LATENCY_RESEARCH.md#reusing-warm-geometry-across-pin-orders)

The [drag-result patch](../website/live/drag-result.patch) backports
`013d1fc8`, which is already upstream. Browser pointer pacing, shelf
coverage, snapshot restoration, and VNC tuning live in the preview.

## Run the archived r21 checkpoint

R21 keeps a pin when a native drag is cancelled with Escape and skips the
global pointer and window-position queries after a successful drop. It
backports the drag-result handling from Docking's `013d1fc8` to the pinned
guest package in both preview modes.
[Native drag results and measurements](LIVE_DEMO_LATENCY_RESEARCH.md#native-drag-end-and-cancellation)

On longitude the two archives and their checksum files are in
`artifacts/live-checkpoint/`. Start from a fresh checkout at `f2f6665b`.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint"/docking-live-r21-{runtime,research}.tar.sha256
tar -xf "$checkpoint/docking-live-r21-runtime.tar"
tar -xf "$checkpoint/docking-live-r21-research.tar"
git apply "$checkpoint/r21-working-tree.patch"
npm --prefix website ci
npm --prefix website run dev
```

The [archived r21 preview](http://127.0.0.1:8203/#try-docking) and
[archived r20 comparison](http://127.0.0.1:8202/#try-docking) run on
longitude. The local r21 image was repacked from r20 using the
[guest drag-result patch](../website/live/drag-result.patch). Both guest
snapshots were recaptured with the same pose table.

### Repeat the r21 drag diagnostics

The r21 research archive includes the instrumented guest, the
native drag driver, and reports for drag-end and overlap updates.
Use the staged r21 website to load the same EROFS image.

```sh
lab=artifacts/live-work/popup-position
DOCKING_TRACE_SITE=artifacts/live-work/r21-stage/website/dist \
DOCKING_DRAG_SNAPSHOT="$lab/r21-coverage-configure.snapshot.gz" \
DOCKING_DRAG_MODES=legacy,standard,incremental,legacy,standard,incremental \
DOCKING_DRAG_CYCLES=1 node "$lab/probe-r21-drag-result.mjs" > "$lab/r21-drag.log"
python3 "$lab/report-r21-drag-end.py" "$lab/r21-drag.log"
python3 "$lab/report-r20-coverage-time.py" "$lab/r21-drag.log"
xvfb-run -a /usr/bin/python3 "$lab/check-coverage-configure.py"
```

The layout and pacing experiments are under `r20-openbox-*` in the
same archive. The moving-window overlap prototype and its browser
timings are available for the next comparison.

## Run the archived r20 checkpoint

R20 reduces stale pointer events during native pin dragging. The
accelerated website coalesces held motion at 72 ms when the left press
starts inside the native dock input region. The guest keeps the real
GTK drag and pin order. [Paired drag timings and native event trace](LIVE_DEMO_LATENCY_RESEARCH.md#coalescing-pointer-input-during-a-native-drag)

The runtime and research archives and their checksum companions are
under `artifacts/live-checkpoint/` on longitude. Extract the archives
in a checkout at `f2f6665b` and use the source patch with the runtime.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint"/docking-live-r20-{runtime,research}.tar.sha256
tar -xf "$checkpoint/docking-live-r20-runtime.tar"
tar -xf "$checkpoint/docking-live-r20-research.tar"
git apply "$checkpoint/r20-working-tree.patch"
npm --prefix website ci
npm --prefix website run dev
```

The [archived r20 preview](http://127.0.0.1:8202/#try-docking) and
[archived r19 comparison](http://127.0.0.1:8201/#try-docking) run on
longitude. R20 uses the same disk and reduced-motion snapshot as r19.
The accelerated snapshot carries the native input rectangle and has the
same pose table.

### Repeat the drag-input timing

Use the archived r19 website and the r19 diagnostic snapshot included
in the r20 research archive.

```sh
lab=artifacts/live-work/popup-position
DOCKING_TRACE_SITE=artifacts/live-work/r19-stage/website/dist \
DOCKING_DRAG_MODES=standard,pace72,pace72,standard DOCKING_DRAG_CYCLES=2 \
  node "$lab/probe-r19-drag-pace.mjs" > "$lab/drag-pace.log"
python3 "$lab/report-r19-drag-pace.py" "$lab/drag-pace.log"
python3 "$lab/report-r18-drag.py" "$lab/drag-pace.log"
```

## Run the archived r19 checkpoint

R19 keeps the reordered pins in memory during each real GTK drag and saves
the final order on drag-end in both preview modes. The accelerated guest
also updates the shelf at slot crossings while the button is still held.
[Drag measurements](LIVE_DEMO_LATENCY_RESEARCH.md#pin-reordering-during-native-drag)

The runtime and research archives are on longitude under
`artifacts/live-checkpoint/`. Copy them with their checksum companions
into that directory in a fresh checkout at `f2f6665b`.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint"/docking-live-r19-{runtime,research}.tar.sha256
tar -xf "$checkpoint/docking-live-r19-runtime.tar"
tar -xf "$checkpoint/docking-live-r19-research.tar"
git apply "$checkpoint/r19-working-tree.patch"
npm --prefix website ci
npm --prefix website run dev
```

The [archived r19 preview](http://127.0.0.1:8201/#try-docking) and
[archived r18 comparison](http://127.0.0.1:8200/#try-docking) run on
longitude. The local r19 disk was repacked from r18 using
[the drag persistence patch](../website/live/drag-save.patch). Both
snapshots were recaptured, and the accelerated pose table is identical.

### Repeat the drag timing

Use the archived r18 static website for the guest disk. The r19 research
archive includes the two r18 diagnostic snapshots and their drivers.

```sh
lab=artifacts/live-work/popup-position
DOCKING_TRACE_SITE=artifacts/live-work/r18-stage/website/dist \
DOCKING_DRAG_SNAPSHOT="$lab/r18-drag-flush.snapshot.gz" \
DOCKING_DRAG_MODES=standard,force,force,standard DOCKING_DRAG_CYCLES=2 \
  node "$lab/probe-r18-drag.mjs" > "$lab/drag-pair.log"
python3 "$lab/report-r18-drag.py" "$lab/drag-pair.log"
```

## Run the archived r18 checkpoint

R18 uses a one-pixel native shelf invalidate for click, zoom, and pointer
leave while the browser presents the shelf. The [Folder Stack and VNC
measurements](LIVE_DEMO_LATENCY_RESEARCH.md#routing-click-animations-through-the-small-shelf-redraw)
include the full-width rectangle counts and the real GTK popup timings.

The runtime, source patch against `f2f6665b`, diagnostic guests, and
measurements are in the r18 archives under `artifacts/live-checkpoint/`
on longitude. From that base, copy the runtime and research tar files
and their checksum companions to that directory.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint"/docking-live-r18-{runtime,research}.tar.sha256
tar -xf "$checkpoint/docking-live-r18-runtime.tar"
tar -xf "$checkpoint/docking-live-r18-research.tar"
git apply "$checkpoint/r18-working-tree.patch"
npm --prefix website ci
npm --prefix website run dev
```

The [archived r18 preview](http://127.0.0.1:8200/#try-docking) and
[archived r17 comparison](http://127.0.0.1:8199/#try-docking) run on
longitude. The r18 disk and reduced-motion snapshot have the same bytes
as r17. The accelerated snapshot is newly captured, with the same dock
position table.

## Run the archived r17 checkpoint

R17 reuses the native GTK context-menu window for ordinary right-click
menus. Each open rebuilds the rows from the current dock and applet
state. [Native X11 trace and paired results](LIVE_DEMO_LATENCY_RESEARCH.md#reusing-realized-native-context-menu-windows)

The runtime and research archives and their `.sha256` companions are in
`artifacts/live-checkpoint/` on longitude. The research archive includes
the patch against `f2f6665b`, the X11 profiler source, captured trials,
and browser drivers. From a fresh checkout at that base, copy the archives
and checksums into the checkpoint directory and run:

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint"/docking-live-r17-{runtime,research}.tar.sha256
tar -xf "$checkpoint/docking-live-r17-runtime.tar"
tar -xf "$checkpoint/docking-live-r17-research.tar"
git apply "$checkpoint/r17-working-tree.patch"
npm --prefix website ci
npm --prefix website run dev
```

The [archived r17 preview](http://127.0.0.1:8199/#try-docking) and
[archived r16 comparison](http://127.0.0.1:8198/#try-docking) run on
longitude. The local image was repacked from r16 with the context-menu
patch. The [guest build guide](../website/live/README.md) builds the same
code from the pinned release package.

### Repeat the native menu trace

Extract the r17 research archive and build an r16 site using its archived
runtime for the guest disk. Give the driver the r16 static output directory
and the diagnostic snapshot from the r17 research archive.

```sh
lab=artifacts/live-work/popup-position
DOCKING_TRACE_SITE=artifacts/live-work/r16-stage/website/dist \
DOCKING_POPUP_SNAPSHOT="$PWD/$lab/r16-menu-reuse.snapshot.gz" \
DOCKING_POPUP_SCENES=clock,background DOCKING_POPUP_CYCLES=4 \
DOCKING_POPUP_VARIANTS=standard,pool,pool,standard \
  node "$lab/probe-r16-x11-trace.mjs" > "$lab/menu-comparison.log"
python3 "$lab/report-r16-x11-trace.py" "$lab/menu-comparison.log"
```

Use `pool,standard,standard,pool` for the reverse run order. The archive
contains the interposer source and compiled ARM64 library. The
`capture-r16-menu-reuse.mjs` script accepts the original r16 EROFS
as a positional argument after `--motion` when recapturing the trace with
Node's WebAssembly JSPI flag.

## Run the archived r16 checkpoint

R16 builds the Add Applet menu and its category contents on selection.
Its Folder Stack reuses painted labels during the original native
animation. [Native popup traces and paired results](LIVE_DEMO_LATENCY_RESEARCH.md#opening-native-menus-and-drawing-folder-stack-labels)

The runtime and research archives and their `.sha256` companions are in
`artifacts/live-checkpoint/` on longitude. The research archive includes
the source patch against `f2f6665b`, timed guest traces, and the browser
drivers. From a fresh checkout at that base, copy the archives and their
checksums into `artifacts/live-checkpoint/` and run:

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint"/docking-live-r16-{runtime,research}.tar.sha256
tar -xf "$checkpoint/docking-live-r16-runtime.tar"
tar -xf "$checkpoint/docking-live-r16-research.tar"
git apply "$checkpoint/r16-working-tree.patch"
npm --prefix website ci
npm --prefix website run dev
```

The [archived r16 preview](http://127.0.0.1:8198/#try-docking) and
[archived r15 comparison](http://127.0.0.1:8197/#try-docking) run on
longitude. The snapshot geometry matches r15 byte for byte. The local r16
image was repacked from r15 after applying the two guest patches. The
[guest build guide](../website/live/README.md) also builds r16 from the
pinned release package.

## Run the archived r15 checkpoint

The archived r15 preview's accelerated guest reopens
the painted native Calendar window when the selected date and focus
allow it. The first open and opens following a date change use GTK's
ordinary path. [Measured Calendar stages and results](LIVE_DEMO_LATENCY_RESEARCH.md#reusing-the-painted-native-calendar-window)

The verified runtime and research archives are in
`artifacts/live-checkpoint/` on longitude, with their `.sha256` companions.
The research archive includes the source patch, instrumented snapshots,
captured timings, and browser test drivers.

For a fresh checkout at `f2f6665b`, copy both archives and checksums
into `artifacts/live-checkpoint/` and run from the checkout root.

```sh
checkpoint=artifacts/live-checkpoint
sha256sum --check "$checkpoint"/docking-live-r15-{runtime,research}.tar.sha256
tar -xf "$checkpoint/docking-live-r15-runtime.tar"
tar -xf "$checkpoint/docking-live-r15-research.tar"
git apply "$checkpoint/r15-working-tree.patch"
npm --prefix website ci
npm --prefix website run dev
```

The [archived r15 preview](http://127.0.0.1:8197/#try-docking) and
[archived r14 comparison](http://127.0.0.1:8196/#try-docking) run on
longitude. The r15 disk has the same bytes as r14. Its accelerated and
ordinary snapshots were captured separately and its position table
matches r14 byte for byte.

## Run the archived r14 checkpoint

The r14 preview is available on longitude for comparison. The runtime files and
checksums are in `artifacts/live-checkpoint/docking-live-r14-runtime.tar`
and `docking-live-r14-runtime.tar.sha256`. Extract the archive from the
checkout root. The corresponding source changes and lab files are in
`artifacts/live-checkpoint/docking-live-r14-research.tar`. The archive includes
`r14-working-tree.patch` against `f2f6665b`. Apply it to that base when
moving the working tree to another clone.

```sh
sha256sum --check artifacts/live-checkpoint/docking-live-r14-runtime.tar.sha256
tar -xf artifacts/live-checkpoint/docking-live-r14-runtime.tar
npm --prefix website ci
npm --prefix website run dev
```

The [archived r14 preview](http://127.0.0.1:8196/#try-docking) and
[archived r13 comparison](http://127.0.0.1:8190/#try-docking) are both
available on longitude. Use the [guest build guide](../website/live/README.md)
to regenerate the runtime from the current source. The local r14 image
reuses the verified r13 filesystem and adds the compiled Openbox helper.
The ordinary and accelerated r14 snapshots were captured separately.
The accelerated position table matches r13 byte for byte.

## Run the archived r13 checkpoint

The original handoff uses r13. The handoff release contains the tested r13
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
- On longitude, Hextile shortened warm Calendar opens by 51–112 ms
  in two paired Chrome runs. The accelerated preview now prefers it
  for native desktop updates. [Encoding comparison](LIVE_DEMO_LATENCY_RESEARCH.md#vnc-encoding-for-native-window-updates)
- The separate Broadway trial keeps the standard desktop and displays the real
  Clock Calendar on a second GTK display. The prepared trial measured a
  502 ms median for the first open and 186–231 ms for repeat closes in
  separate paired tests. Full-desktop Broadway and HTML icon layers had
  poor or inconsistent hover results. [Broadway measurements](LIVE_DEMO_LATENCY_RESEARCH.md#gtk-3-broadway-as-a-display-path)

## Native performance candidates for upstream

The native changes are in the `docking/` portion of `f2f6665b` on
`perf/live-preview`. Review and measure each change on upstream/master in a
native session.

1. Stop click animation redraws at the monotonic deadline in
   `docking/ui/hover.py`. The guest test went from 22 redraw requests to three
   at the median for a 350 ms animation. Calendar open time stayed about the
   same. [Redraw measurements](LIVE_DEMO_LATENCY_RESEARCH.md#stopping-redraws-after-the-click-animation-expires)
2. Skip screen-space reservation refreshes when an applet update leaves the
   dock's resting extent unchanged. Reuse the geometry frame already built
   for the input region when refreshing hover. Exercise monitor and scale
   changes, applets with variable width, and autohide on desktop.
   [Reservation measurements](LIVE_DEMO_LATENCY_RESEARCH.md#skipping-reservation-refreshes-on-applet-repaint)
   [Geometry frame measurements](LIVE_DEMO_LATENCY_RESEARCH.md#reusing-the-input-frame-during-applet-refreshes)
3. On X11, reuse pointer-event window coordinates and the strut tracker's
   cached external work area for popup placement. The work-area lookup
   median fell from 94 ms to 4 ms in the browser guest. Validate changing
   panels, mixed-scale monitors, and pointer entry without motion.
   [Work-area measurements](LIVE_DEMO_LATENCY_RESEARCH.md#reusing-the-x11-work-area-for-popup-placement)
   [Pointer measurements](LIVE_DEMO_LATENCY_RESEARCH.md#reusing-x11-pointer-event-coordinates-for-tooltip-refreshes)

When validating on desktop, record hover frame gaps and release-to-visible
time alongside callback counts and CPU time. In the browser guest, a faster
lookup sometimes coincided with longer visible pauses elsewhere in the
frame. Compare the first Calendar open and subsequent opens separately.

The r14 Openbox and display changes and r15's offscreen Calendar reuse live
under `website/live/`. The r15 timing includes the browser guest compositor
and display path.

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
Paired Chrome runs on longitude are recorded in the
[popup timing results](LIVE_DEMO_LATENCY_RESEARCH.md#native-popup-mapping-on-longitude).
The fixed-anchor probe on longitude is `probe-longitude.mjs`. To repeat the
comparison from the archive, use the Clock's center for every click and reverse
the mode order in a fresh guest.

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

## Run the shelf-only compositor trial on longitude

The trial uses the archived r13 desktop and browser-painted shelf. It
redirects the X11 dock frame alone and leaves native application windows
on the regular TigerVNC link. Chrome saw warm Calendar opens improve
by 36–82 ms across two comparisons. Close timing moved in both directions.
The trial restores the full compositor if the shelf stream disconnects.
Graphical Firefox also showed shorter sustained hover gaps in two run
orders. A native translucent GTK popup and the demo folder stack exposed a
black background with shelf-only redirection. Use the regular site for
those interactions. [Sustained hover and transparency results](LIVE_DEMO_LATENCY_RESEARCH.md#sustained-hover-with-and-without-the-full-compositor)
[Selective compositor timings](LIVE_DEMO_LATENCY_RESEARCH.md#redirecting-only-the-x11-shelf)

Rebuild the trial from the frozen r13 site on longitude.

```sh
DOCKING_SELECTIVE_BASE=artifacts/live-work/r13-dist-frozen \
  python3 artifacts/live-work/browser-paint/build-selective-site.py
node artifacts/live-work/browser-paint/serve-selective-site.mjs
```

Open [the shelf-only trial](http://127.0.0.1:8187/#try-docking) on longitude.
The regular site is available on port 8000. The trial's code and logs are
in `artifacts/live-checkpoint/docking-live-longitude-research.tar`. The
archive includes the reviewed r13 browser changes as
`artifacts/live-checkpoint/longitude-working-tree.patch`.
The subsequent sustained hover and native-transparency work is in
`artifacts/live-checkpoint/docking-live-sustained-research.tar`, including
the current tracked patch, drivers, screenshots, and verified logs.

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
