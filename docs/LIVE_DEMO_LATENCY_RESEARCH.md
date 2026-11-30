# Live Docking interaction latency

Source audit, November 28, 2026. The website builds the Docking 2.35.0 ARM64 release with Unkernel `0.2.0-261127-3b71fa5` and noVNC `1.7.0`. The guest package cache identifies x11vnc `0.9.17-1` and xcompmgr `1.1.8-1+b1`. Docking references below point to the shipped tag. [Image recipe](../website/live/build-image.sh#L26), [Pinned browser dependencies](../website/package.json#L25), [Docking 2.35.0](https://github.com/edumucelli/docking/tree/v2.35.0), [Unkernel release](https://github.com/pithings/unkernel/releases/tag/v0.2.0-261127-3b71fa5)

## Baseline interaction path

Browser pointer or keyboard events become RFB input messages inside noVNC. `vncChannel()` copies each outgoing message into a `WritableStream` for `vm.connect(5900)`. Unkernel carries those bytes over vsock to the guest loopback TCP listener. x11vnc injects input into Xvfb, where Docking handles the resulting X11 events in GTK. A repaint travels back through the X11 framebuffer, x11vnc's change detection and RFB encoding, the same byte stream, and noVNC's canvas rendering. The HTTP origin serves the guest's static files. Input and framebuffer messages stay inside the browser and guest. [Website channel](../website/live/desktop.mjs#L41), [Guest VNC command](../website/live/session.sh#L49), [Unkernel guest TCP API](https://github.com/pithings/unkernel#talk-over-vsock), [RFB display and input protocol](https://www.rfc-editor.org/rfc/rfc6143.html#section-3)

The early snapshot probes already demonstrated that matching browser pointer messages move the X11 pointer and press or release button 1. A correct RFB packet, guest pointer mask, or locally rendered cursor only establishes that part of the path. For example, early snapshots could display a mapped Docking shelf and accept X11 input while Docking's D-Bus service was still starting. The capture waits for an `Items1.ListPinnedIds` reply. Measure visual changes and application behavior as well as input delivery. [Earlier research and test criteria](LIVE_DEMO_RESEARCH.md#snapshots-and-acceptance-checks), [Readiness check](../website/live/session.sh#L40), [noVNC cursor API](https://github.com/novnc/noVNC/blob/v1.7.0/docs/API.md)

## Confirmed sources of delay and work

| Stage | What the code does |
| --- | --- |
| Browser input | noVNC normally forwards the first mouse move immediately and coalesces subsequent moves to a 17 ms minimum spacing. Button events flush a queued move and send the new button mask immediately. Wheel input is converted to discrete RFB button steps after accumulating 50 pixels of delta. Touch long-press has its own 1,000 ms threshold. These rules affect different gestures. [noVNC pointer input](https://raw.githubusercontent.com/novnc/noVNC/v1.7.0/core/rfb.js#L1082), [noVNC wheel and gestures](https://raw.githubusercontent.com/novnc/noVNC/v1.7.0/core/rfb.js#L1152), [Touch gesture timing](https://github.com/novnc/noVNC/blob/v1.7.0/core/input/gesturehandler.js) |
| Browser scheduling | Both boot and snapshot restore run Unkernel inline on the page thread. The code records a previous stall with worker-message I/O. The SDK defaults to one virtual CPU and both local snapshot headers record one. The browser thread also handles DOM events, the RFB stream adapter, and canvas updates. Unkernel's guest scheduler can yield to the browser through JSPI and a `MessageChannel`. ARM64 user programs run through Unkernel's interpreter and JIT. Host event-loop delay and time spent executing the guest can therefore contribute to the same interaction. Their shares need measurement. [Inline boot and restore](../website/live/desktop.mjs#L81), [Unkernel emulator and default CPU](https://github.com/pithings/unkernel#-how-it-works), [Worker transport](https://github.com/pithings/unkernel#run-it-in-a-worker) |
| Guest drawing | Xvfb runs at 1920×1080 and xcompmgr `-n` performs simple client-side X11 compositing for the transparent Docking shelf. The wallpaper paints a Cairo gradient on draw. noVNC's `scaleViewport` changes the CSS display size while keeping the guest framebuffer resolution. 1080p is 2.25 times the pixel area of 720p and four times 540p. RFB traffic depends on how many rectangles change and how they encode. [Guest display](../website/live/session.sh#L20), [Guest compositing](../website/live/session.sh#L34), [Wallpaper drawing](../website/live/desktop.py#L13), [Browser scaling setup](../website/live/desktop.mjs#L138), [noVNC canvas scaling](https://raw.githubusercontent.com/novnc/noVNC/v1.7.0/core/display.js), [xcompmgr modes](https://manpages.debian.org/trixie/xcompmgr/xcompmgr.1.en.html) |
| Guest framebuffer polling | x11vnc runs with `-noxdamage`, disabling the changed-region hints that normally reduce scan work on quiet screens and help discover small changes quickly. `-input_eagerly` changes when LibVNCServer processes pending input. The script leaves x11vnc's polling, update deferral, naps, and slow-poll detection at defaults. The package manual gives nominal 20 ms poll and update delays, recent-input tuning, and longer sleeps up to about 1.5 seconds when its slow-poll or idle conditions apply. These are adaptive settings and a possible contribution to long-tail delay. Their activation in a given run needs evidence. [Guest x11vnc flags](../website/live/session.sh#L49), [Exact Debian x11vnc manual](https://manpages.debian.org/trixie/x11vnc/x11vnc.1.en.html) |
| Browser framebuffer handling | The adapter copies each incoming stream chunk into an `ArrayBuffer`, then calls noVNC synchronously. noVNC holds new framebuffer parsing while the previous display queue drains. It may wait for an image decode before later drawing commands can proceed. If continuous updates are unavailable, each completed update triggers the next incremental request. This creates a potential throughput limit even over guest loopback. [Website receive loop](../website/live/desktop.mjs#L62), [noVNC framebuffer handling](https://raw.githubusercontent.com/novnc/noVNC/v1.7.0/core/rfb.js), [noVNC display queue](https://raw.githubusercontent.com/novnc/noVNC/v1.7.0/core/display.js) |

## Docking's deliberate timing

- **Hover and zoom.** On motion, GTK updates pointer coordinates, rebuilds the shelf geometry, applies the input region, and schedules a redraw. `schedule_redraw()` coalesces work through a 16 ms GLib timer. Enter and leave zoom curves take 120 and 200 ms respectively with 16 ms ticks. These durations describe the change in zoom after interaction. With the GTK loop or framebuffer pipeline under load, the visitor can see fewer animation frames and a later first change. [Motion handler](https://github.com/edumucelli/docking/blob/v2.35.0/docking/ui/input_controller.py#L254), [Redraw scheduling](https://github.com/edumucelli/docking/blob/v2.35.0/docking/ui/dock_window.py#L478), [Zoom animation](https://github.com/edumucelli/docking/blob/v2.35.0/docking/ui/effects.py#L206)
- **Tooltips and previews.** New tooltip content can build its applet widget on the input call stack, then show through a coalesced GLib idle callback. A running-window preview deliberately waits 400 ms before showing and 300 ms before hiding. X11 creates preview thumbnails synchronously by reading window pixels and scaling them. The 100 ms preview refresh timer is conditional on an asynchronous backend. [Tooltip update](https://github.com/edumucelli/docking/blob/v2.35.0/docking/ui/tooltip.py#L389), [Preview show delay](https://github.com/edumucelli/docking/blob/v2.35.0/docking/ui/hover.py#L313), [Preview hide and refresh policy](https://github.com/edumucelli/docking/blob/v2.35.0/docking/ui/preview.py#L145), [X11 thumbnail capture](https://github.com/edumucelli/docking/blob/v2.35.0/docking/platform/backends/x11/impl/preview_capture.py#L54)
- **Clicks and app launch.** Docking records coordinates on button press, then hit-tests and executes the action on release within the drag threshold. A launcher can refresh native window tracking before spawning a process. Chrome, Firefox, Sublime Text, and PyCharm demo entries start a new Python/GTK process to show their guest windows. The Terminal and Files entries launch xterm and PCManFM. Click animation continues independently of process startup. [Button release and actions](https://github.com/edumucelli/docking/blob/v2.35.0/docking/ui/input_controller.py#L385), [Launcher refresh and spawn](https://github.com/edumucelli/docking/blob/v2.35.0/docking/ui/input_controller.py#L479), [Demo launch commands](../website/live/seed.py#L24), [Guest demo window](../website/live/desktop.py#L32)

Snapshot download and decompression affect readiness. After restore, the process can still fault in files through HTTP ranges, and the host creates a new JIT instance. Captures request `dropCaches: true`. Those facts make first-use launch delays plausible even if an already-warm shelf is fast. Check the browser's Range requests and compare first and subsequent interactions before assigning a share to disk or compilation. [Snapshot capture](../website/live/capture.mjs#L34), [Snapshot load](../website/live/desktop.mjs#L81), [Unkernel snapshot and disk SDK](https://github.com/pithings/unkernel/releases/tag/v0.2.0-261127-3b71fa5)

## What would distinguish the bottlenecks

- Compare DOM event to RFB send, send to guest X11 input, and guest change to visible canvas pixels. A prompt guest X11 event followed by a late canvas change puts the delay later in the path. Split that interval again with a guest paint marker and the first incoming changed RFB rectangle.
- Toggle X DAMAGE on the same running desktop and repeat the same deterministic interaction. A faster changed rectangle with stable X11 input timing points to capture. Track actual poll or render intervals before attributing a delay to a specific x11vnc sleep heuristic.
- Compare a native 720p guest with 1080p using the same pinned icons, same capture flags, and the same interaction. CSS scaling alone leaves guest scan and encode work intact. Compare inline and working worker builds separately using event-loop or long-frame measurements.
- Time ordinary shelf zoom, opening a running-window preview, and launching a new guest app as separate actions. The 400 ms preview dwell and Python/GTK startup apply to specific actions. The existing browser test polls screenshots at 1.2 second intervals and accepts up to ten attempts, which measures eventual hover behavior. [Existing hover test](../website/test/live.mjs#L60)

## Controlled measurements



### Setup

I measured the corrected live preview in headless Chromium 156 on this x86-64
machine. The tests used the same responsive ARM64 snapshot, 1920×1080 Xvfb,
one guest vCPU, and loopback HTTP for assets. After the first desktop frame, I
moved from the middle of the wallpaper to the Firefox pin. The browser probe
timed the pointer handler, the outbound RFB packet, and the first change in a
region around the pin. A companion X11 probe sampled the pointer at 25 ms
intervals. A second run sampled native framebuffer pixels about every 65 ms
and reported changes in the same icon region. Those probes add work and give
sampled bounds. The browser and guest clocks were checked over a 109–125 ms
round trip. The native-draw intervals use one guest clock. Hover samples are a
small local experiment with one action and one browser.

### Confirmed results and work items

1. **Input and presentation can each stall for seconds.** The page's pointer
   handler sent the first RFB pointer packet in the same millisecond in all
   four baseline samples. The browser saw the corresponding X11 pointer
   after 59, 82, 174, and 2,069 ms, including the probe's sampling and stream
   delivery. The icon region changed after 601, 2,205, and 3,359 ms in the
   three visible samples. The fourth showed no visible change within 6.5 s.
   In two separately instrumented examples, the native X11 icon region
   changed 637 ms and 1,858 ms after the guest pointer changed. The browser
   still took another 870 ms and 2,004 ms after receiving those native
   observations. One test saw a native change with no browser change in the
   observation window. Work on input dispatch through the guest and on
   forwarding completed frames as separate problems. Profile x11vnc's
   capture/encoding and noVNC's decode/canvas steps to split the latter.

2. **Full-frame polling spends guest CPU.** The actual x11vnc status reported
   XDamage off and 10 ms each for polling and update deferral. On the same
   live guest I enabled XDamage temporarily and verified the active setting.
   During short windows without additional pointer input, x11vnc went from
   64 ticks over 7.20 guest seconds to 14 over 6.84. Xvfb went from 165 to 69
   ticks across the same windows. The pointer probe ran in both windows.
   Response times with XDamage enabled still ranged from a fast frame to
   seconds and included a missed visible change. Work item is to enable
   reliable damage tracking and verify repaint correctness, CPU use, and
   missed-frame rates together. A command to restore the old setting returned
   success while the query still reported XDamage on, so that later block
   does not provide a second off sample.

3. **The live demo competes with browser drawing.** In a short observation
   window, the static page's median animation-frame gap was 17 ms and its
   95th percentile was 33 ms. The live demo with the kernel on the page thread
   measured 33 ms and 83 ms respectively during a window without additional
   input. Active hover samples had maximum observed frame gaps of 100–150 ms.
   Repeated pauses of more than a second occurred with no reported browser
   long task in some samples. Browser responsiveness and guest scheduling
   both deserve separate measurements. I also restored the same snapshot in
   Unkernel's message-based worker with XDamage off. The idle frame gaps
   stayed at 33 ms median and 83 ms at the 95th percentile. Visible hover
   took 967, 1,730, and 4,203 ms, with one sample beyond 6.5 s. Treat a
   worker-only change as low priority for this pipeline. Measure a
   shared-memory transport separately if we pursue it.

4. **Some visible waits are deliberate.** Docking coalesces redraws on a 16 ms
   timer and animates zoom in over 120 ms. A running-window preview waits 400
   ms before its capture. Measure ordinary hover, menu activation, and window
   preview as separate actions. The timing difference between software
   capture at 1080p and a smaller guest framebuffer is a useful next
   experiment, with the same dock proportions and hit targets.

## Changes and follow-up measurements

The interactive panel now matches the tour’s 960-pixel maximum display width.
The 1280×720 guest has 56% fewer pixels than the 1080p baseline and fits all
29 pins at Docking’s 32-pixel icon size. TigerVNC combines the X11 and VNC
servers and removes the separate framebuffer polling process. The kernel runs
in a worker, and the RFB adapter reuses whole receive buffers. WhatsApp and
Telegram initialize WebKit when opened, which removed four hidden WebKit
processes observed in the active guest. [Guest display](../website/live/session.sh),
[TigerVNC manual](https://manpages.debian.org/trixie/tigervnc-standalone-server/Xtigervnc.1.en.html),
[Browser desktop](../website/live/desktop.mjs),
[Guest applet patch](../website/live/webapps-on-demand.patch)

| Local Chromium measurement | 1080p baseline | Updated 720p guest |
| --- | --- | --- |
| First visible Firefox-pin hover change | 601, 2,205, 3,359 ms, and one beyond 6,500 ms | 359, 524, 702, 887 ms |
| Idle animation-frame gap, 95th percentile | 83 ms | 67 ms |

With the integrated display and worker, all four hover repaints arrived even
before deferring WebKit, at 1,287–2,226 ms. The final measurements are four
local hover samples and cover the path through the emulated guest. The guest
still took up to 343 ms to report the new X11 pointer position in those
samples, including the pointer probe’s sampling and stream delivery.

## Sustained interaction after startup

I swept the pointer back and forth over the 29 icons after the real guest had
settled. Each Chromium sweep delivered roughly 260 pointer events over six
seconds. The canvas recorded 10–28 updates touching the shelf per sweep, with
pauses of 0.8–1.9 seconds. Firefox ESR recorded 21 and 23 updates in two
3.6-second sweeps, with longest gaps of 948 and 592 ms. These counts can
include unrelated applet repaints in the same region.

The browser sent input about every 23–27 ms, and the browser-side writable
queue did not fill. Synchronous noVNC message handling accounted for 76–152 ms
per six-second sweep. That measurement excludes asynchronous image decoding
and browser compositing. In a separate instruction-profiled run, 774 of 1,265
new samples landed in TigerVNC and 473 in guest Python. Xtigervnc, pixman,
Python, and libjpeg were the most sampled binaries. Instruction samples show
where the guest executes code. They do not measure how long the user is
waiting on each process.

Forcing raw VNC rectangles sent 17.5–20.5 MiB during a 3.5-second sweep and
produced four or five shelf updates. The normal compressed path sent much
less data and delivered more updates. The steady-state issue is visible in
both browsers and calls for less work in the guest’s drawing and display
path.

### Direct framebuffer comparison

The experimental guest uses Xorg’s fbdev driver and Unkernel’s framebuffer
and virtual input APIs. It keeps the same Docking release, shelf, wallpaper,
and 1280×720 guest size. Chromium verified hover, the Clock calendar and
context menu, keyboard exit, and Reset on this build. Firefox confirmed the
desktop still renders through the bottom edge.

| Same workstation, after the desktop was ready | Current VNC preview | Direct framebuffer |
| --- | --- | --- |
| Changes in the same Firefox shelf region, three 3.6-second sweeps | 8, 19, 25 | 1, 1, 7 |
| Time to open the Clock context menu in four Chromium trials | 1.23–8.07 s | 0.65–1.97 s |

The Firefox measurement sampled the same pixels above the moving pointer
in both versions. An earlier framebuffer trace counted changes to the
software cursor as shelf updates. The table uses the cursor-free measurement.
The direct display is available separately on localhost port 8081, while
port 8000 uses the faster shelf path from the Firefox sweep.

Even with VNC removed, Pixman accounted for 608 of 1,446 new guest
instruction samples during four sweeps, followed by 310 in the Python
interpreter. This points to software rendering and Docking’s application
work inside the guest as remaining constraints. The samples measure guest
instructions. They do not assign end-to-end latency to individual functions.
The isolated two-vCPU guest, alternate VNC encodings, and reduced pointer
event rate produced no consistent shelf repaint improvement in these trials.

### Compact starter shelf

Each layout ran in the same TigerVNC and Unkernel setup. After settling and a
warm-up sweep, Firefox ESR made five 3.6-second passes over the middle 304
guest pixels. The pixel sample excluded the pointer. The initial 12 pins
keep the Applications menu, a browser icon, Terminal, Files, the folder stack,
and applets that can be tried in the offline guest.

| Layout | Shelf pixel changes per sweep | Median |
| --- | --- | --- |
| 29 pins at 1280×720 | 0, 9, 24, 6, 22 | 9 |
| 12 pins at 1280×720 | 17, 9, 6, 12, 14 | 12 |
| 12 pins at 960×540 | 25, 17, 14, 14, 26 | 17 |

The smaller framebuffer has 44% fewer pixels than 1280×720. The 12-item
960×540 layout had the highest median in this local comparison. The longest
gap between detected changes on that layout was 1,187 ms. These counts can
include applet repaints, and the five sweeps represent one workstation.

### Steady-state work in the compact preview

The website kept playing the hero GIF and the scrolling list while the
desktop was visible. In alternating runs in one Firefox session, pausing
these animations raised the median from 9 to 11 visible shelf changes per
3.6-second sweep. The median of the longest gaps fell from 1,459 to 1,152 ms.
The page now shows the still image when the hero is offscreen or the desktop
is in view and pauses the scrolling list while the desktop is in view.
[Page code](../website/app.js), [Browser check](../website/test/browser.mjs)

X11 motion already supplies the pointer's position in root and widget
coordinates. Using their difference removes the synchronous X11 requests
previously needed to place tooltips. A tooltip that is already visible now
moves only when its clamped position changes. In two separate Firefox
sessions with the same disk and verified snapshot restores, five measured
sweeps produced `0, 1, 7, 2, 9` visible changes before this patch and
`12, 9, 8, 6, 7` after it. The longest measured gap between consecutive
changes fell from 2,089 to 1,184 ms. Host load and snapshot state varied,
so the size of that improvement is uncertain.
[X11 motion handling](../docking/ui/input_controller.py),
[GTK position queries](https://raw.githubusercontent.com/GNOME/gtk/gtk-3-24/gdk/x11/gdkwindow-x11.c#L3016)

Opening the dock's context menu previously decoded 58 applet icons even
when the visitor chose a command outside the applet catalog. Loading icons on
category selection reduced median warm GTK menu construction from 84 to 7 ms
in a native Xvfb isolation test. Those timings cover menu construction inside
GTK and exclude display transport.
[Menu implementation](../docking/ui/menu.py)

TigerVNC's XRender hook tracks the requested destination rectangle before
the picture clip takes effect. The default xcompmgr copies its entire backing
pixmap to the root window with that clip, so shelf-only changes can register
as damage to all 518,400 pixels. TigerVNC's automatic framebuffer comparison
is disabled at the demo's Tight compression level zero. Automatic X11
compositing bypassed the copy but turned the lower desktop black in Firefox.
[TigerVNC Composite hook](https://github.com/TigerVNC/tigervnc/blob/v1.15.0/unix/xserver/hw/vnc/vncHooks.c#L599-L638),
[TigerVNC comparison settings](https://github.com/TigerVNC/tigervnc/blob/v1.15.0/common/rfb/VNCSConnectionST.cxx#L322-L328)

The patched compositor keeps the backing pixmap and copies it with an
X11 graphics context clipped to the original damage region. TigerVNC's
`CopyArea` hook honors that clip. It requires no extra synchronous X11
query and preserves composition of the transparent dock. In three
Firefox sweeps per compositor, with the otherwise unchanged guest and
website, the median transmitted rectangle shrank from 65,280 to 9,804
pixels. The bottom pixels matched in both sessions.
[Compositor patch](../website/live/xcompmgr-clip.patch),
[TigerVNC clipped copy](https://github.com/TigerVNC/tigervnc/blob/v1.15.0/unix/xserver/hw/vnc/vncHooks.c#L1353-L1414)

| After warmup | Stock compositor | Clipped copy |
| --- | --- | --- |
| Visible shelf updates per 3.6-second sweep | 14, 10, 31 | 28, 29, 44 |
| Median RFB bytes per sweep | 1,459,536 | 597,670 |
| Longest interval without a visible shelf change, including sweep edges | 1,771 ms | 945 ms |

The independent native X11 control sent the same 120 pointer moves with
both compositors. Traffic fell from 25.83 to 2.43 MiB. The shelf stayed
transparent, and the Clock menu opened and dismissed. The timings include
browser scheduling, and the two sweeps lasted 4.8 and 4.2 seconds. A
separate cold start with the clipped compositor before Docking repeated
the visual checks without X11 errors.
[Native reference setup](LIVE_DEMO_RUNTIME_RESEARCH.md#native-tigervnc-measurement)

In two additional Firefox runs with the clipped compositor, alternating
Tight compression levels zero and one cut median traffic by 78%. The
median rate of visible updates was essentially unchanged, and brief stalls
persisted at both levels. The preview keeps compression level zero.
[TigerVNC compression settings](https://raw.githubusercontent.com/TigerVNC/tigervnc/v1.15.0/common/rfb/TightEncoder.cxx#L45-L55)

Suppressing JPEG advertisement in a final-guest Firefox session increased
median traffic from 0.67 to 3.21 MB per sweep and reduced median visible
changes from 17 to 10.5. The preview keeps the standard JPEG capability.

Switching GTK to image surfaces, disabling Pixman's ARM NEON routines, and
using the single-vCPU shared-memory worker transport produced no consistent
improvement across short Firefox sweeps. Removing VNC Fence after negotiation
left median Clock context-menu time near 3.2 seconds in both cases. Starting
without Fence switched the server to pull updates and missed all four Clock
menu trials within 8.5 seconds each. The native amd64 control kept much
shorter stalls with the same VNC encoder, suggesting a substantial cost in
guest execution and the browser-to-guest transport.
[Native and alternate runtime measurements](LIVE_DEMO_RUNTIME_RESEARCH.md)

The combined build loaded on localhost in Firefox and Chromium. Two
Firefox runs had medians of 16 visible changes per 3.6-second sweep, with
worst stalls of 2.26 and 1.17 seconds. The second run sampled only the
central shelf. In a separate Chromium instruction profile of the combined
build, 450 of 717 new samples were in TigerVNC and 248 in Python processes.
Pixman, TigerVNC, libjpeg, and the Python executable were the most sampled
binaries. Two 3.5-second sweeps spent 39 and 37 ms in synchronous browser
RFB processing. The browser rendered at its usual cadence during that
sample, while the decoded display updates still had 405–406 ms p95 gaps.
Results vary with host load, and the profile counts instructions instead
of assigning elapsed time to each component.

### GIF switch and eleven-item shelf

The page starts on the GIF and requests the guest image only after a visitor
chooses **Live demo**. Switching back to **GIF** aborts startup or stops the
running guest. A browser test checks that the guest exits and a later switch
starts a fresh session. In live mode the GIF rests on its still image and the
marquee pauses while the desktop is visible.
[Mode implementation](../website/live/demo.mjs), [Live test](../website/test/live.mjs)

An eleven-item test guest allowed the browser harness to vary TigerVNC's
framebuffer comparison and frame cap without restarting Docking. The harness
swept across the middle 304 pixels of the shelf for 3.6 seconds and counted
visible changes above the pointer. In four Firefox runs per setting, forced
framebuffer comparison reduced median display traffic from 277 to 178 kB and
raised median visible changes from 13.5 to 17.5. The median longest gap also
increased from 697 to 747 ms. Chromium measured longer gaps with forced
comparison in its two measured passes. Changing the cap from 30 to 20 or
40 frames per second, or using Tight compression level one, gave mixed
results in Chromium. The preview keeps the current settings for live motion.
[TigerVNC framebuffer comparison](https://raw.githubusercontent.com/TigerVNC/tigervnc/v1.15.0/common/rfb/VNCServerST.cxx#L773-L802)

### Tooltip construction and rendering trials

Docking used to build a custom tooltip widget before its idle callback ran.
If the pointer moved away or a menu opened first, the callback was canceled
after the widget had already been built. The callback now builds the widget
only if it is still going to show it. An X11 regression test checks a rapid
two-item pass and verifies that only the last item's builder runs.
[Tooltip callback](../docking/ui/tooltip.py), [Regression test](../tests/ui/test_tooltip.py)

Firefox ESR swept the same on-page shelf region in each variant. Each sweep
lasted 3.6 seconds and sampled the pixels above the cursor. The first sweep of
each session warmed it up. The smaller guest had 31% fewer pixels. The JPEG
trials alternated quality levels in one session, while the other variants used
separate restores of the same guest image.

| Variant | Measured sweeps | Median visible changes | Median longest pause | Median p90 pause |
| --- | --- | --- | --- | --- |
| 960×540, current settings | 4 | 19.5 | 397 ms | 292 ms |
| JPEG quality 4 instead of 6 | 3 | 17 | 384 ms | 363 ms |
| 800×450 guest, same page size | 4 | 15 | 468 ms | 372 ms |
| 200 ms tooltip dwell | 4 | 18 | 475 ms | 424 ms |
| Cairo image surface for the shelf | 4 | 16 | 552 ms | 479 ms |
| Rebuilt guest with deferred tooltip widgets | 4 | 21.5 | 331 ms | 283 ms |

All variants reached the real desktop and preserved its bottom edge. The
smaller framebuffer reduced median display traffic from 1.15 MB to 0.30 MB
per sweep. The current settings delivered more shelf changes and shorter p90
pauses than the experimental rendering changes. The updated preview keeps
those settings and skips construction of canceled tooltips. The rebuilt guest
ran in a separate Firefox session. Four sweeps on this workstation show a
modest improvement, with individual results still varying.
[TigerVNC JPEG settings](https://raw.githubusercontent.com/TigerVNC/tigervnc/v1.15.0/common/rfb/TightJPEGEncoder.cxx#L40-L59)

### GTK redraw scheduling and virtual sockets

Pointer motion now queues a draw on GTK's frame clock immediately. Firefox ESR
ran the same 3.6-second central shelf sweep against the previous guest and the
immediate-redraw variant. The table shows medians across four measured sweeps
after warmup. Visible changes exclude the cursor.

| Run order | Longest pause before | Longest pause with immediate redraw | p90 pause before | p90 pause with immediate redraw |
| --- | ---: | ---: | ---: | ---: |
| Previous guest first | 475 ms | 399 ms | 296 ms | 268 ms |
| Immediate redraw first | 459 ms | 391 ms | 266 ms | 210 ms |

The median visible change count was 23–24 per sweep. Applet actions now also
use the X11 button event's root coordinates for popup and tooltip placement.
The GTK tests verify that these actions reuse the window origin. The browser
trials of opening the Clock menu varied from one click to the next.
[Input handling](../docking/ui/input_controller.py)

One test guest exposed both TigerVNC's loopback TCP listener and a Unix listener
via a direct AF_VSOCK relay. The median longest pause was 369 ms through TCP
and 368 ms through the relay. A separate idle echo test gave a median of 1 ms
for both paths across 25 interleaved round trips each. The demo keeps the
built-in TCP adapter.
[Unkernel virtual sockets](https://github.com/pithings/unkernel/blob/3b71fa5/README.md#talk-over-vsock)

### Browser assets and guest libraries

The browser fetched three Unkernel files totaling 12.63 MB and 0.58 MB of
noVNC modules during startup. The website build now publishes just those
Unkernel files and their license notices. Omitting the other package files
saves 2.84 MB of build output. The requested browser bytes stay the same.
Forcing a cold boot by returning HTTP 404 for the snapshot reached the same
desktop with the same three runtime files and 129.24 MB of guest image ranges.
[Website build](../website/build.mjs)

The default demo used software rendering through GTK, Cairo and XRender.
TigerVNC nevertheless mapped the 118 MiB Mesa LLVM library. Disabling GLX and
DRI3 kept LLVM out of the X server's process and reduced a test snapshot from
67.71 MB to 48.59 MB. The Firefox test still displayed the bottom of the
desktop and opened the Clock context menu. The guest keeps the linked GL
libraries on disk for package compatibility. The capture also uses gzip level
8 with the browser's existing decoder. On the previous capture that level
saved 1.69 MB on its own. The combined build ships a 48.52 MB snapshot, down
from 67.71 MB before these changes. A fresh Chromium session fetched 4.46 MB
of image ranges before the first usable frame. The combined build's four
measured Firefox sweeps had a median longest pause of 336 ms. That run also
verified the lower desktop edge, Clock context menu and return to the GIF.
[Guest X server](../website/live/session.sh), [Snapshot capture](../website/live/capture.mjs)

WebKitGTK and JavaScriptCore occupy about 125 MiB on the uncompressed guest
filesystem. They were absent from the starter desktop's process mappings and
are loaded on demand by the WhatsApp and Telegram applets. The measured
interaction path spends more time in the guest's CPU rendering and encoding
than in browser RFB handling. The profiles above point to Pixman, TigerVNC and
Python as the candidates to measure for any further motion work.

### Direct X11 damage and raw pixels

I tested two bypasses of VNC encoding with the 960×540, eleven-item desktop.
Both used an ARM64 helper that captured changed pixels with MIT-SHM and sent
them over a virtual socket. The browser painted the rectangles into the
existing canvas and retained RFB for real X11 pointer and keyboard input.
The first helper read damage from the root window. The second received damage
bounds from xcompmgr before it subtracted opaque windows from the region.
Both showed the lower edge and opened the Clock context menu in Firefox.

| Path | Median visible changes | Median longest pause | Median bytes per sweep | Median warm Clock menu open |
| --- | ---: | ---: | ---: | ---: |
| Current TigerVNC | 25.5 | 325 ms | 1.65 MB | 1,069 ms |
| Raw pixels from root-window damage | 18.5 | 436 ms | 8.68 MB | 568 ms |
| Raw pixels from compositor damage | 17.5 | 497 ms | 11.28 MB | 443 ms |

The motion figures use four 3.6-second sweeps per variant after a warmup.
The menu timing uses three opens after the first open and includes browser
automation. The raw paths traded quicker individual clicks for slower motion.
The compositor path still carried damage across much of the dock window for
small shelf changes. Sending less damage from the renderer would reduce work
for either transport. Disabling the VNC LastRect extension also disconnected
Firefox during motion, so the current preview retains the standard negotiation.
[Compositor clipping](../website/live/xcompmgr-clip.patch), [TigerVNC update encoding](https://github.com/TigerVNC/tigervnc/blob/v1.15.0/common/rfb/EncodeManager.cxx#L289-L337)

Clipping the GTK surface copy to the current and previous shelf bounds reduced
the median frame damage from 65,280 to 32,034–34,243 pixels. The median bytes
per sweep fell 17–18% in both run orders. The median longest pause improved
from 353 to 335 ms in the first comparison and increased from 333 to 403 ms
in the reverse comparison. Using Cairo recording surfaces to compute exact
ink bounds produced more visible changes in one session, with a 450 ms
median longest pause. The shipping renderer retains its original drawing path.

Passing captured pixels through an Unkernel shared file still moved a median
of 9.36 MB per sweep. Comparing pixels before publishing them cut this to
0.72 MB. The median visible changes were 19.5 for shared capture and 18.5 for
shared capture with comparison, versus 24.5 for the TigerVNC control in the
JIT experiment. This identifies guest work outside byte transport as a cost
that remains even after narrowing the raw rectangles.
[Unkernel shared files](https://github.com/pithings/unkernel/blob/3b71fa5/README.md#share-memory)

With JIT enabled, compilation consumed 17–37 ms per measured 3.6-second
sweep. The longest individual compile was 3 ms and the worker recorded no GC
nudges during the sweep samples. Interpreter-only mode dropped the median
visible change count from 24.5 to 15 and increased the median longest pause
from 321 to 513 ms. Keep JIT enabled for the preview.
[Unkernel guest execution](https://github.com/pithings/unkernel/blob/3b71fa5/README.md#-how-it-works)

Replacing the compositor backing pixmap with an MIT-SHM pixmap eliminated the
guest capture client. The browser could read the composed desktop directly.
Reading complete frames moved a median 52.88 MB per sweep and delivered 10.5
visible changes. A ring of changed row bounds reduced transfer to 12.0 MB per
sweep. It delivered eight visible changes, since a paint that started between
reads invalidated the in-flight copy. Both variants opened the Clock context
menu and preserved its desktop background in the one-CPU test.

One two-vCPU Firefox session used the browser's shared transport. Standard
TigerVNC with two CPUs delivered 22 visible changes per sweep with a 312 ms
median longest pause. Pinning TigerVNC to one guest CPU and Docking and the
compositor to the other yielded 22.5 changes and a 348 ms median longest pause.
The one-CPU message transport delivered 24.5 changes with a 321 ms pause in
the JIT control above. These trials show no clear win from assigning more
guest CPUs on this host.
The shared-pixmap trial with two CPUs confirmed that the browser could read
the mapped pages in place. It delivered 16.5 visible changes per sweep and a
624 ms median longest pause with the changed-row reader.

Timing the GTK callbacks inside the guest found median times of 105–157 ms
for the dock renderer and 15–49 ms for the geometry builder. These are wall
times in the instrumented guest and include time spent waiting on X11 or
being scheduled. Icon drawing was the largest timed part of the renderer.
Snapping unscaled icons to whole pixels gave mixed repaint results in Firefox.
The geometry builder now reuses the widths from its existing resting layout,
and the layout engine computes resting centers and final positions in one pass.
The isolated ARM64 guest benchmark checked identical geometry across 41 pointer
positions and alternated the implementations over six samples. Its median
geometry time fell from 10.88 to 10.34 ms per frame. A run with other work
on the host showed mixed times, as did full browser motion.
[Dock layout](../docking/core/layout.py), [GTK geometry](../docking/ui/geometry.py)

### Google Chrome comparison

I repeated the same 3.6-second pointer sweep in the installed Google Chrome
158.0.8127.88 and Firefox ESR 153.7.0 on the Intel test machine. Both ran
headless at 1440×1020 with the 960×540, eleven-pin desktop. Each row uses the
four sweeps after warmup. A clear shelf change required more than ten sampled
pixels above the cursor to differ by over 24 summed RGB levels. This filter
reduces the effect of small JPEG differences. Pauses in the table are between
those changes and exclude the sweep edges.

| Browser and variant | Median clear shelf changes | Median longest pause | Median warm Clock context-menu open |
| --- | ---: | ---: | ---: |
| Chrome, layout build | 23 | 367 ms | 519 ms |
| Firefox, layout build | 19.5 | 433 ms | 684 ms |
| Chrome, previous build | 23 | 308 ms | 474 ms |
| Chrome, Cairo recording | 31.5 | 375 ms | 566 ms |
| Firefox, Cairo recording | 23 | 412 ms | 814 ms |

The first Chrome pass also tested clipping the existing renderer, snapping
unscaled icons and sending raw changed pixels. The median visible change
counts were 30, 27 and 22, respectively, compared with 26.5 for the previous
build and 41 for Cairo recording. Those counts use the original any-pixel
change test. Some context-menu probes in the first pass missed the target.
The table uses the repeated pass, in which each row opened and dismissed the
Clock menu and returned to the GIF.

The installed Chrome passed the live integration test on both the default and
recording builds. The test exercises hover, the Clock calendar, the eleven
starter pins, the lower desktop edge, keyboard exit, reset and the GIF switch.

### Shelf flicker and hover motion

The first hover check accepted any visual change. A saved frame from the
recording variant showed the entire shelf missing, and an extended Chrome
pointer sweep reproduced the drop from 448 foreground samples to zero. The
live test now checks that the shelf stays visible throughout a pointer sweep
as well as checking that hover changes its pixels. The previous recording
measurements can include frames from this flicker.
[Live visual check](../website/test/live.mjs)

Replaying the recording into an explicit ARGB back buffer before painting to
X11 kept the shelf visible through two Chrome interaction runs and all five
Firefox sweeps. It delivered 20.5 clear changes per sweep in Chrome, compared
with 24 for the standard renderer in the same comparison. The corresponding
numbers in Firefox were 15 and 20. The local experimental URL now opens the
standard offscreen renderer used by the main preview.
[Renderer's atomic paint path](../docking/ui/renderer.py)

Ordinary pointer motion could start the 140 ms reorder slide on icons that
kept their order. In the renderer regression test, the second pointer position
left one icon 31.3 pixels behind its computed zoom position. A trial reserved
the slide for actual reorders and removed a pending redraw timeout when GTK
supplied a frame early. Its Chrome median fell from 23.5 to 13.5 clear changes
per sweep, and the median longest pause grew from 326 to 605 ms. The Firefox
sweep kept the shelf visible and had a 579 ms median longest pause. Both
preview links use the earlier hover motion. Timer cancellation on its own
produced 13 clear changes per Chrome sweep and a 533 ms median longest pause.
The adjacent standard run recorded 23.5 changes and a 309 ms pause. The
browser build retains its original redraw scheduling.

### Following the pointer through the guest

I timestamped pointer messages at the browser's VNC adapter, Docking's
`_on_motion` and renderer callbacks inside the guest, and canvas copies in
Chrome. The browser and guest clocks were aligned by a short exchange before
and after each run. The probe buffered its GTK timestamps in memory and wrote
them after the interaction. Every 3.6-second sweep sent 156 pointer packets.
The current preview handled seven or eight of those positions in Docking and
drew 14–17 frames per sweep. Chrome still delivered 216 animation callbacks
per sweep. The gap explains why the pointer can move smoothly over a shelf
that changes pose only a few times. Pixel changes also include animations
after a single motion event, so they overstate how often the shelf follows
a fresh position.

In the current build, median render time across the six individual sweeps
ranged from 75 to 105 ms. The six median gaps between clear shelf changes
ranged from 133 to 217 ms. The renderer timing includes time spent waiting on
X11 or the guest scheduler. For isolated pointer jumps, the median from handing
the packet to the browser's VNC adapter to GTK dispatch was 174–247 ms in the
two control runs. That interval includes guest transport, X11, and GTK event
dispatch. The probe did not time those three stages separately.
[GTK input and draw callbacks](../docking/ui/input_controller.py)

The first trial reused up to 128 icon rasters at whole-pixel sizes. It kept
the fractional icon positions and the existing offscreen paint. The second
trial started Docking with GTK's core X11 input path in place of XInput2.

| Chrome trial | Sweeps | Median GTK motion events | Median clear shelf changes | Median longest pause | Worst pause |
| --- | ---: | ---: | ---: | ---: | ---: |
| Current preview | 6 | 7.5 | 20 | 400 ms | 483 ms |
| Cached icon rasters | 6 | 8.5 | 21.5 | 315 ms | 683 ms |
| Core X11 input | 3 | 10 | 20 | 385 ms | 417 ms |

The cached build reduced the median time to dispatch isolated pointer jumps
to 22–34 ms in two runs. The continuous motion result was more variable in
both browsers. In Firefox, the median longest pause across four warm sweeps
fell from 367 to 343 ms and the worst pause increased from 447 ms to 1 s. The
shelf remained visible in all five Firefox sweeps and the Clock context menu
opened and dismissed. The main preview retains its renderer after the longer
stalls observed with the cache in both browsers.
[GTK 3 X11 device selection](https://raw.githubusercontent.com/GNOME/gtk/gtk-3-24/gdk/x11/gdkdevicemanager-x11.c#L30-L71)

A follow-up probe captured the X server's motion timestamp from GDK alongside
the callback start. Across 12 isolated pointer jumps, the median was 18 ms
from the browser's VNC adapter to the X server and 89 ms from the X server to
Docking's callback. The latter reached 339 ms. Only two of those waits
overlapped a traced Docking draw callback. This puts most of the measured
input delay after TigerVNC has handed the event to X11, before Docking's motion
handler starts. The probe does not distinguish event scheduling from work in
other GTK callbacks or the X server.
[TigerVNC input enqueue](https://raw.githubusercontent.com/TigerVNC/tigervnc/v1.15.0/unix/xserver/hw/vnc/vncInput.c#L137-L152)
[Xorg pointer timestamp](https://raw.githubusercontent.com/mirror/xserver/master/dix/getevents.c#L1549-L1555)

Disabling GDK motion compression delivered 64, 34 and 20 motion callbacks
in three sweeps, but the same sweeps left time for only two, zero and zero
Docking draws. Old pointer positions queued for seconds. Delivering every
position to the existing geometry and hover code is too much work for the
guest under sustained input. The main preview keeps compression enabled.
[GDK motion event queue](https://raw.githubusercontent.com/GNOME/gtk/gtk-3-24/gdk/gdkevents.c#L238-L297)

A second input trial kept only the latest motion event in Docking before
running the geometry and hover handlers from a GLib idle callback. With GDK
compression off, this prevented the seconds-long backlog and restored
drawing in all three sweeps. Its median visual result was 16 clear changes
and a 433 ms longest pause, compared with 20 changes and 400 ms for the
current preview. The idle prototype stayed in the test build.

### Work inside geometry and painting

A Chrome probe measured callback wall time and Docking thread CPU time during
the same pointer jumps and sweeps. For the current guest, the median geometry
build took 41 ms on the wall clock, with 18 ms of Docking CPU time. The input
shape update and remaining hover work took 1.3 ms and 6.7 ms respectively.
Rendering took 93 ms on the wall clock and 46 ms of Docking CPU time. That
leaves both work inside Docking and time spent waiting as targets.

Reusing unscaled icon pixmaps on the X11 server preserved the fractional zoom
transform and lowered median render time to 86 ms, with 43 ms of Docking CPU
time. During three continuous sweeps, it delivered a median of 18 clear shelf
changes with a longest-pause median of 433 ms. The adjacent control recorded
19 changes and a 317 ms pause. The main preview keeps its existing Cairo
source-surface path.
[Cairo Xlib surfaces](https://cairo.freedesktop.org/manual/cairo-XLib-Surfaces.html)

The same control spent a median of 11 ms on each of six changed background
blur hints across 112 draws. The guest compositor ignores these hints.
Skipping them produced 20 median clear changes and a 483 ms longest-pause
median across three sweeps. Blur hints are an occasional cost in this
configuration.

Replacing per-item frozen dataclass construction with named tuples and
reusing the edge padding and empty rectangles preserved identical output
at all 41 sampled pointer positions in the ARM64 guest. In six alternating
samples the isolated geometry median fell from 10.01 to 8.84 ms per frame.
[Geometry builder](../docking/ui/geometry.py)

The renderer now retains the pixbuf associated with each cached icon surface.
GdkPixbuf sets dimensions at construction. The hot path can validate that
pixbuf by identity, while pixbuf-like icons with mutable dimensions keep the
size check. The regression test covers both a resize and object replacement.
[Renderer cache](../docking/ui/renderer.py), [GdkPixbuf dimensions](https://docs.gtk.org/gdk-pixbuf/property.Pixbuf.width.html)

In two Chrome sessions per build, the new geometry and icon cache lowered
median Docking thread CPU time from 44–46 to 39–40 ms per draw and from
18–19 to 16–17 ms per geometry build. Timing callbacks included the pointer
steps and sweeps. The instrumented tests still showed similar visible motion.
Across the six sweeps the current build recorded 21 median clear changes
and a 358 ms longest-pause median. The combined changes recorded 20 and
375 ms respectively.

The browser-side paint queue showed little buildup in the six instrumented
sessions. For shelf copies that followed framebuffer completion by more than
1 ms, the median gap from the latest completed update was 1.2–1.4 ms across
sessions. The queue contained at most one operation when those shelf copies
ran. The pauses in these samples build up earlier in the display path.

The rebuilt guest also ran without Python timing probes. Chrome compared the
two builds in both orders, with eight 3.6-second sweeps per build after
warmup. Firefox ran four warm sweeps per build.

| Browser | Clear shelf changes, old → new | Longest-pause median, old → new | Worst pause, old → new |
| --- | ---: | ---: | ---: |
| Chrome | 23 → 25.5 | 359 → 343 ms | 1,117 → 934 ms |
| Firefox | 20 → 22 | 367 → 416 ms | 447 → 468 ms |

The Chrome median for warm Clock context menus rose from 518 to 589 ms in
the two comparisons. The separate Firefox median fell from 803 to 771 ms.
The new guest passed the shelf visibility checks and opened the Clock applet
in both browsers. The local preview now serves the rebuilt image. The
continuous-motion pauses still need work.

### Compositor waits and JPEG encoding

The guest compositor calls `XSync` after copying each damaged region back to
the desktop. A probe measured its repaint requests and switched between
`XSync` and `XFlush` between sweeps in the same guest. Both modes left the
existing clipping and buffered composition in place. XSync waits for the
server to process preceding requests, so these times include server work and
queueing. XFlush sends the requests without that completion wait.
[Xlib output buffering](https://xorg.freedesktop.org/archive/current/doc/libX11/libX11/libX11.html#Handling_the_Output_Buffer)

| Chrome compositor and encoder mode | Clear changes per sweep, median | Longest-pause median | Time in sync or flush per composition, median |
| --- | ---: | ---: | ---: |
| XSync, default JPEG SIMD | 25 | 302 ms | 78 ms |
| XFlush, default JPEG SIMD | 23 | 308 ms | Under 1 ms |
| XSync, scalar JPEG | 20 | 359 ms | 85 ms |
| XFlush, scalar JPEG | 22.5 | 342 ms | Under 1 ms |

Each row uses four 3.6-second sweeps after warmup. The shelf stayed visible
through all sweeps and the Clock menu opened and dismissed. Removing the
round trip removed the compositor's wait while leaving the visible pauses
similar. Disabling ARM SIMD in TigerVNC's JPEG encoder reduced shelf change
counts and produced one 900 ms gap. The local preview keeps the synchronous
compositor and default JPEG SIMD.
[libjpeg-turbo ARM dispatch](https://github.com/libjpeg-turbo/libjpeg-turbo/blob/3.1.0/simd/arm/aarch64/jsimd.c#L123-L141)

A second probe timed the public Pixman compositing and blit calls and libjpeg
encoding inside TigerVNC. Across eight warm sweeps, the median 3.6 seconds of
motion used 963 ms of TigerVNC thread CPU time for JPEG, 861 ms for Pixman
compositing, and 137 ms for blits. In the longest recorded 617 ms display
gap, these calls accounted for only 64 ms of measured CPU time. Their cost
limits steady throughput, while longer stalls can include substantial time
elsewhere in the guest. The trace covers the named calls and does not account
for every X server operation.
[TigerVNC JPEG path](https://github.com/TigerVNC/tigervnc/blob/v1.15.0/common/rfb/JpegCompressor.cxx#L198-L237)

Changing the negotiated chroma sampling independently of the JPEG quality
setting lowered median encoder CPU time from 669 ms at 4:4:4 to 552 ms
at 4:2:2 and 571 ms at 4:2:0. These four warm sweeps per setting all used
quality 79 with the same guest. Received JPEG headers confirmed the expected
sampling factors. About 40% of JPEGs in each subsampled run still used full
chroma, consistent with TigerVNC's high-quality refresh path.
[TigerVNC JPEG presets and overrides](https://raw.githubusercontent.com/TigerVNC/tigervnc/v1.15.0/common/rfb/TightJPEGEncoder.cxx#L40-L63),
[TigerVNC refresh encoding](https://raw.githubusercontent.com/TigerVNC/tigervnc/v1.15.0/common/rfb/EncodeManager.cxx#L434-L449)

Without the probes, the built-in level 5 preset at 4:2:2 and quality 77
increased median clear changes from 24.5 to 25.5 in Chrome and from 19 to
20.5 in Firefox. Chrome's longest-pause median stayed at 309 ms. Firefox's
fell from 433 to 423 ms, while its median warm Clock menu time rose from
743 to 892 ms. Both presets passed the shelf visibility and menu checks.
The main preview keeps level 6.

### Narrowing the X11 shelf's visible bounds

I applied a centered X11 bounding shape to the default dock window and kept
the 960×540 desktop, layout, input region and window origin. The X server
clips drawing to the window's effective bounds. With a 640-pixel shape, the
TigerVNC probe measured 225 ms less median JPEG CPU and 85 ms less Pixman
compositing CPU per 3.6-second sweep. All sampled shelf pixels remained
visible. One sweep still had a 783 ms pause.
[X11 Shape semantics](https://xorg.freedesktop.org/archive/X11R7.7/doc/libXext/shapelib.html)

The uninstrumented Chrome run alternated the full region and two narrower
regions in a single guest. Each row uses four warm sweeps. The Firefox
comparison used four warm sweeps per build.

| Browser and visible width | Median clear changes | Longest-pause median | Worst pause |
| --- | ---: | ---: | ---: |
| Chrome, 960 px | 22 | 341 ms | 384 ms |
| Chrome, 640 px | 25 | 309 ms | 500 ms |
| Chrome, 560 px | 28.5 | 292 ms | 400 ms |
| Firefox, 960 px | 19.5 | 382 ms | 384 ms |
| Firefox, 560 px | 19.5 | 385 ms | 500 ms |

Firefox's median RFB traffic fell from 1.49 MB to 0.37 MB per sweep with
560 pixels. Its median warm Clock context-menu time fell from 696 to
643 ms. This shows that painting the transparent margins has a measurable
cost. The fixed-width local prototype suits the starter shelf. A general
change would need to accommodate new pins, scaling, and different dock
positions before applying the narrower bounds.

### Adaptive X11 bounds

I tested two ways to let the visible region grow with pins. One resized
and recentered the GTK window. The other adjusted the X11 bounding shape
while keeping the window origin and the desktop at 960×540. Both used the
resting geometry with extra space for zoom, click effects and drag insertion.
The width grew in 32-pixel increments so a minor layout change could keep
the current region. The X11 shape grew from 576 to 672 pixels after pinning
three running apps and returned to 576 after removing them. The starter shelf
returned to eleven pins, the Clock anchor stayed at the same screen location,
and the bottom wallpaper stayed visible.

Each comparison used four warm Chrome sweeps per variant. The physical
window reduced median display traffic from 1.96 MB to 0.48 MB per sweep.
It still sent damage rectangles as tall as the window, and the median
longest gap rose from 317 to 336 ms. The separate adaptive-shape run reduced
traffic from 1.26 MB to 0.42 MB and the median longest gap from 541 to 399 ms.
Its median clear changes increased from 17 to 19.5, while the warm Clock
menu took 935 ms at the median. The absolute timings vary across sessions.
Neither variant consistently improved both hover and menu response. The
main preview retains its existing bounds.

### Keeping icon position and size together during hover

Docking calculates zoomed size and position in the same geometry pass. The
renderer paints the new size immediately, while its 140 ms slide can keep the
icon near its previous position for the first frame. I tried sharing one
interpolated geometry for both. Pointer events reused the current hit frame
and the draw applied one intermediate position for small movements before
settling at the pointer. Existing slides remained available for reorders.

In four warm Chrome sweeps per variant this reduced median clear shelf changes
from 25 to 16. The median longest pause rose from 300 to 467 ms, and the worst
pause rose from 317 to 567 ms. The real shelf stayed visible throughout the
integration sweep, and the Clock calendar, eleven starter pins, reset and GIF
switch all passed. The earlier scheduling produced more intermediate frames
on the tested machine. Firefox also retained the shelf, opened the Clock
context menu and returned to the GIF. Its four warm sweeps recorded 13.5
median clear changes and a 623 ms median longest gap in this variant.

A narrower trial kept the frame scheduling and moved icons 45% of the way
toward their new position on the first hover frame. The remaining distance
uses the existing 140 ms ease. Reorders and active drags keep their earlier
motion. Four warm Chrome sweeps increased median clear changes from 25 to
27. The median longest pause stayed at 325 ms and the worst observed pause
fell from 449 to 350 ms. Median warm Clock context-menu time rose from 440
to 515 ms. Chrome's visibility, Clock calendar, reset and GIF checks passed.
In Firefox, median clear changes fell from 22.5 to 19 and the median longest
pause rose from 325 to 466 ms across four warm sweeps per variant. The shelf
remained visible throughout, and the Clock context menu and GIF switch also
passed. The adjustment is available in the local experiment for comparison
with the main preview.

### Avoiding unused work during shelf draws

I skipped the shelf highlight clip when there was no active item or drop
target. The trial also avoided calculating suppressed debug output, reused
the edge padding within each frame, and painted unscaled icons directly.
Those changes produced identical pixels in 136 software Cairo frames
covering the four edges, zoom, running indicators, click effects, and an
insertion gap. In alternating isolated host runs the median CPU time fell
from 0.564 to 0.539 ms per frame. Repeating the same software-surface check
inside the ARM64 guest also produced identical pixels. The median fell from
26.11 to 24.90 ms per draw across six alternating samples, with overlapping
sample ranges.

The browser runs still showed similar or longer pauses. Each Chrome build
ran eight warm sweeps across two runs with reversed launch order. Firefox
ran four warm sweeps per build. The shelf stayed visible and passed the
Clock and GIF checks. The local preview keeps its current rendering path.

| Browser | Median clear changes, current → trial | Median longest pause, current → trial | Worst pause, current → trial |
| --- | ---: | ---: | ---: |
| Chrome | 26 → 25 | 280 → 300 ms | 349 → 667 ms |
| Firefox | 21.5 → 22.5 | 370 → 443 ms | 403 → 964 ms |

I also cached the resting layout between pointer updates. The output matched
in 120 cases, including an insertion gap, changes to icon widths, a collapsed
item, and a theme change. In six alternating samples inside the ARM64 guest,
median geometry CPU time was 8.46 ms before and 8.33 ms after. The sample
ranges overlapped, so that timing did not establish a clear speedup.

### Scheduling the dock and display processes

I used Linux nice values inside the running one-CPU guest to change the main
threads' relative CPU priority. The guest reported the requested values after
each change. Chrome tested the three adjustments between two runs at the
default priority, with two warm sweeps per adjustment and four for the default.
[Unkernel task switching](https://github.com/pithings/unkernel/blob/3b71fa5/README.md#-how-it-works),
[Linux scheduler nice values](https://docs.kernel.org/scheduler/sched-nice-design.html)

| Docking, TigerVNC, compositor nice values | Median clear changes | Median longest pause |
| --- | ---: | ---: |
| 0, 0, 0 | 23.5 | 300 ms |
| −5, 0, +2 | 23 | 400 ms |
| 0, −5, −2 | 21.5 | 317 ms |
| 0, 0, +7 | 23 | 384 ms |

None of the priority changes shortened the median longest pause in this run.
Keeping the app responsive still depends on the display processes presenting
its frames promptly.

### Spacing browser hover packets

The pinned noVNC client spaces pointer motion packets by at least 17 ms and
flushes queued motion on a button press or release. The local trial increased
that interval only while all buttons were released. Across three 3.6-second
Chrome sweeps, the probe counted 468 sends at 17 ms, 326 at 33 ms, 210 at
50 ms and 158 at 67 ms. The 50 and 67 ms intervals gave fewer clear changes
than the default. [noVNC 1.7.0 pointer handling](https://github.com/novnc/noVNC/blob/v1.7.0/core/rfb.js#L1156-L1205)

The first Chrome session saw a 17 ms decrease in the median longest pause at
33 ms. Repeating in alternating order with four warm sweeps per setting
increased the median longest pause from 342 to 375 ms and lowered median clear
changes from 22 to 20.5. The 33 ms interval also produced an 817 ms pause.

Firefox's first comparison used separate restores, with four warm sweeps
per setting. At 33 ms, median clear changes increased from 20.5 to 26.5,
the median longest pause fell from 449 to 317 ms, and the worst pause fell
from 867 to 404 ms. The shelf stayed visible and the Clock context menu and
GIF switch worked in both sessions.

I then alternated 17 and 33 ms in one running Firefox guest. Each setting
had four measured sweeps after an initial warmup. At 33 ms, median hover
packets per sweep fell from 154 to 107 and median clear changes rose from
21.5 to 23. The median longest pause fell from 367 to 314 ms. The website
build now uses 33 ms for Firefox hover and 17 ms when a mouse button is
held. Other browsers continue to use the noVNC default.

On the rebuilt local site, Firefox sent a median 107 hover packets and
showed 23.5 clear changes per warm sweep, with a 296 ms median longest pause.
The test exercised both pointer timing branches, shelf visibility, the Clock
context menu and the GIF switch. The Chrome live integration and website
tests also passed.

### Following the longest gaps through the display pipeline

I synchronized the browser and guest clocks and traced GTK motion and draws,
the compositor, TigerVNC's Pixman and JPEG calls, and canvas copies in two
Chrome sessions on the current ARM64 image. Each had five measured sweeps
after warmup. The clock calibration intervals were 3–16 ms wide. The traced
sessions saw a median 25.5 clear changes per sweep and a 308 ms median longest
pause. The adjacent uninstrumented guest saw 20 changes and 383 ms across five
warm sweeps, so the trace describes the measured gaps and cannot establish
their frequency in the main preview.

The ten longest measured gaps ranged from 299 to 367 ms. A compositor `XSync`
wait exceeded 200 ms in nine of them. During the longest gap, Chrome continued
to request animation frames and sent sixteen pointer positions. GTK handled
no new motion and completed two draws using the retained position. TigerVNC
started the next JPEG about 288 ms into the gap and noVNC copied it to the
canvas around 361 ms in. The median of the first shelf copy across the ten
gaps arrived about 303 ms after the preceding clear shelf change.

The completed GTK draws in those gaps accounted for a median 74 ms of thread
CPU in their renderers. The traced Pixman and JPEG operations accounted for
another 110 ms of X server thread CPU. The compositor wait can overlap
requests already queued by other X11 clients. It does not measure how much
CPU the compositor itself uses.

### TigerVNC's local bandwidth estimate

TigerVNC can defer a framebuffer update when its socket still has buffered
data or when its Fence-based bandwidth estimate reports congestion. I
overrode only the estimator's result in a guest trial. It still negotiated
Fence and continuous updates and checked for buffered socket data.
[TigerVNC flow control](https://github.com/TigerVNC/tigervnc/blob/v1.15.0/common/rfb/VNCSConnectionST.cxx#L781-L804)

Chrome ran eight warm sweeps per build in both launch orders. Firefox ran
four warm sweeps per build with the current 33 ms hover interval. Both
browsers opened and dismissed the Clock context menu. The estimator bypass
reduced visible shelf updates and increased pauses in both tests.

| Browser | Median clear changes, current → trial | Median longest pause, current → trial | Median warm Clock menu, current → trial |
| --- | ---: | ---: | ---: |
| Chrome | 25 → 20 | 309 → 332 ms | 447 → 528 ms |
| Firefox | 23 → 17 | 347 → 408 ms | 543 → 1,029 ms |

### Drawing into a Cairo image compatible with the target

The experiment asks Cairo to allocate an image surface for efficient transfer
to the Xlib window. The dock still paints into a complete offscreen frame and
copies that frame in one operation. Cairo can choose a compatible image
without requiring the application to manage a separate upload buffer.
[Cairo target-compatible image surfaces](https://cairographics.org/manual/cairo-cairo-surface-t.html#cairo-surface-create-similar-image)

Chrome ran eight warm sweeps per build across two runs in reverse launch
order. Firefox ran four warm sweeps per build. Both showed more intermediate
poses and shorter typical pauses. The prototype sent 18% more bytes per
sweep in Chrome and 11% more in Firefox. Chrome also saw a single 1 s pause
with the prototype. It passed shelf visibility, Clock, reset, and GIF checks.

| Browser | Median clear changes, current → trial | Median longest pause, current → trial | Worst pause, current → trial |
| --- | ---: | ---: | ---: |
| Chrome | 25 → 27 | 275 → 251 ms | 434 → 1,000 ms |
| Firefox | 22 → 23 | 342 → 306 ms | 921 → 383 ms |

### Copying the painted region of the shelf

The final experiment scans the offscreen frame's alpha channel and clips the
window copy to the union of its current and previous painted regions. That
includes displaced pixels that need clearing, so icons can move and the shelf
can shrink. A software Cairo check compared the complete output with a full
copy over eleven frames and matched every pixel, including overlaps, changes
in opacity, and repeated empty frames.

An isolated check in the real guest drew eleven icons over eight frames.
The default Xlib surface made 88 XRender composite calls and 88 ordinary X11
image uploads. The target-compatible image created one MIT-SHM pixmap and
made zero calls to the tested composite and image-upload entry points. This
counts specific X11 calls and omits other requests needed to present a frame.

Two runs per browser gave eight warm sweeps per build. Firefox used the
current 33 ms hover interval. The clipped build passed the visibility and
Clock checks in both browsers and returned to the GIF. Chrome also checked
the calendar, reset and eleven live pins. Median display traffic per sweep
fell from 1.99 to 1.55 MB in Chrome and from 1.78 to 0.67 MB in Firefox.

| Browser | Median clear changes, current → clip | Median longest pause, current → clip | Worst pause, current → clip |
| --- | ---: | ---: | ---: |
| Chrome | 24 → 28 | 317 → 233 ms | 850 → 867 ms |
| Firefox | 21.5 → 22.5 | 342 → 258 ms | 921 → 726 ms |

I repacked the previous image with the renderer patch and its small C helper.
In the packaged Chrome comparison, eight warm sweeps per build increased
median clear changes from 25.5 to 26.5 and reduced the median longest pause
from 309 to 275 ms. The longest observed pause fell from 948 to 617 ms, and
median traffic fell from 2.01 to 0.68 MB per sweep. One run had effectively
the same typical pause, and the reverse run favored the packaged renderer.
Four warm Firefox sweeps of the packaged image had 27.5 median clear changes
and a 283 ms median longest pause. The regular local preview now serves r10.
The live Firefox check on the regular URL recorded 24 clear changes and a
334 ms median longest pause across four warm sweeps. It passed shelf
visibility, hover and drag timing, the Clock context menu, and the GIF
switch. The live Chrome integration also passed on r10.

### Alternating the shared Cairo buffers

On r10, the renderer trace measured 8.8 ms median elapsed time to prepare
and clear the image buffer and 1.6 ms median thread CPU time. The p90 elapsed
time was 49 ms. Drawing the content took 74 ms elapsed and 39 ms of thread
CPU at the median. Flush and clipping took 3.4 ms elapsed at the median,
and submitting the copy took 0.3 ms. Cairo can wait for the X server before
reusing a shared pixmap. The trace includes other waits and scheduling delays
inside those phases. [Cairo shared pixmap synchronization](https://sources.debian.org/src/cairo/1.16.0-5/src/cairo-xlib-surface-shm.c/)

Alternating two compatible image buffers reduced the median prepare and
clear time to 1.6 ms in a separate instrumented session. It left the
median content drawing cost near 39 ms of CPU. The exact pixel comparison
matched full copies across eleven frames, including movement and clearing.
The trace recorded 57–75 JPEG encodes per sweep with two buffers, compared
with 35–40 with one, and showed fewer changes on screen.

In the uninstrumented Chrome comparison, eight warm sweeps per build across
both launch orders showed median clear changes dropping from 25.5 to 21.
The median longest pause rose from 300 to 326 ms and the worst observed
pause rose from 366 to 900 ms. In four warm Firefox sweeps per build, median
clear changes fell from 28 to 23 and the median longest pause rose from
263 to 276 ms. Firefox kept the shelf visible and passed the Clock and GIF
checks. The regular preview keeps one buffer.

### JPEG refresh timing and browser image setup

Using the same r10 guest, I increased TigerVNC's recent-change timer from
50 to 250 ms. Chrome tested both timings in each launch order, with eight
warm sweeps per setting. The median count of high-quality JPEG rectangles
fell from 13.5 to zero, and median traffic fell from 0.64 to 0.35 MB per
sweep. Median clear shelf changes fell from 26 to 23, and the median longest
pause rose from 284 to 292 ms. The first high-quality JPEG after the sweep
arrived 49 and 175 ms after the pointer stopped at 50 ms, and 1,115 and
1,383 ms after it stopped at 250 ms. The warm Clock menu median rose from
478 to 559 ms. The main preview keeps the 50 ms setting.
[TigerVNC refresh scheduling](https://github.com/TigerVNC/tigervnc/blob/v1.15.0/common/rfb/EncodeManager.cxx#L260-L286)

I also handed the same JPEG bytes to the browser as a Blob URL. Image setup
includes creating the image, setting its source, and enqueuing it in noVNC.
It excludes asynchronous decoding. The Blob URLs were released when the
corresponding image loaded or failed. Chrome used eight warm sweeps per
setting in both launch orders. Firefox used four per setting with the
33 ms hover interval. Both Firefox variants kept the shelf visible and
passed the Clock context menu and GIF checks.
[noVNC image setup](https://github.com/novnc/noVNC/blob/v1.7.0/core/display.js),
[Blob URL lifecycle](https://w3c.github.io/FileAPI/#dfn-revokeObjectURL)

| Browser | Median image setup per rectangle, data URL → Blob URL | Median clear changes | Median longest pause | Median warm Clock menu |
| --- | ---: | ---: | ---: | ---: |
| Chrome | 272 → 686 µs | 26 → 27 | 284 → 309 ms | 478 → 441 ms |
| Firefox | 765 → 239 µs | 26 → 28 | 283 → 312 ms | 668 → 823 ms |

The browser setup change had different costs in Chrome and Firefox, and
neither browser showed a shorter typical longest pause. The main preview
keeps noVNC's image setup.

### Tracking a single icon during hover

The count of changed shelf pixels also includes JPEG refreshes and changes
outside the icon being hovered. I added a local check that tracks the
centroid and height of the orange portion of the Firefox icon as the pointer
sweeps over it. The sampler checks after a canvas update and records a new
pose after at least 1.7 guest pixels of centroid movement or 3 pixels of
height change. The pose is estimated from the decoded image, so compression
can move the measured boundary. The sample excludes the time before the
first detected pose change when measuring pauses between poses.

Chrome ran four warm sweeps per configuration from the r10 image, using
shared browser transport for each. The sample region continued to show the
Firefox icon, and the Clock context menu and GIF switch worked in all three
sessions. The two-CPU snapshot uses the same guest image and GTK effects.

| Guest CPUs | Median visible poses | Median of each sweep's largest step | Median longest pause between poses | Worst measured pause |
| --- | ---: | ---: | ---: | ---: |
| One | 18 | 18.5 px | 433 ms | 499 ms |
| One, guest shared device enabled | 19 | 19.5 px | 383 ms | 484 ms |
| Two, guest shared device enabled | 24 | 14.8 px | 301 ms | 600 ms |

The two-CPU configuration showed shorter steps and more poses in this
Chrome run. The observed pauses varied across sweeps. The ordinary URL
uses the one-CPU snapshot. The local comparison server sends the headers
required for browser shared memory. [Unkernel worker transport](https://github.com/pithings/unkernel/blob/3b71fa5/.agents/js.md#L116)

Firefox ran four warm sweeps per CPU count with the guest shared device
enabled and a 33 ms hover interval. It recorded 16.5 median visible poses
with either CPU count. The median of each sweep's largest step fell from
22.7 to 18.6 pixels. The median longest pause between poses fell from 450
to 386 ms, and the worst measured pause fell from 666 to 481 ms. The sampler
used the current canvas bounds for pointer coordinates after an initial run
showed no motion with cached bounds. Both counts kept the icon visible and
passed the Clock menu and GIF checks. The two-CPU Chrome integration also
passed shelf visibility, the Clock calendar, eleven pins, keyboard exit,
reset, and a new live session after returning to the GIF.

### Extending the icon slide

I also extended the renderer's slide duration from 140 to 220 ms on r10.
In four warm Chrome sweeps on the one-CPU message transport, median visible
poses increased from 18 to 19. The median of each sweep's largest step fell
from 19.0 to 15.2 pixels. The median longest pause between poses increased
from 417 to 440 ms, and the worst measured pause rose from 465 to 550 ms.
The Firefox icon remained visible and the Clock context menu opened. The
main preview retains the original slide timing.
[Icon slide implementation](../docking/ui/renderer.py)

### Timing the two-CPU display pipeline

I traced the same r10 image with two guest CPUs and shared browser
transport. The Chrome run included five warm 3.6-second sweeps. The guest
and browser clock offsets were bounded within 0.9 ms before and after the
run. Chrome sent 156 pointer packets per sweep. Docking handled 13–16 motion
callbacks and drew 23–31 frames. This trace counts changes across the shelf,
including updates outside the tracked Firefox icon. It recorded 37–44 clear
changes per sweep and longest pauses from 181 to 367 ms.

Preparing and clearing the Cairo buffer took 14.8 ms elapsed and 1.6 ms of
thread CPU at the median. The 90th percentile elapsed time was 90 ms, and
the longest preparation took 215 ms with 4.8 ms of thread CPU. The content
draw took 51 ms elapsed and 49 ms of thread CPU at the median. Scanning for
painted pixels and clipping took 2 ms elapsed, and submitting the copy took
0.2 ms. This measures elapsed time inside each renderer phase, including any
time spent waiting on the X server or being scheduled.

During the 367 ms visible gap, Docking completed draws 149 and 244 ms into
the gap. The next visible update was encoded as two JPEG rectangles between
315 and 355 ms. noVNC finished reading that update at 356 ms and copied it
to the canvas at 357 ms. The compositor had two synchronization waits,
one lasting 86 ms and the other still active at the next visible frame.
Those waits can overlap other X server work. The measured Pixman composite,
JPEG, and blit calls used 89, 38, and 13 ms of X server thread CPU within the
gap. The browser delivered 21 animation callbacks. This traced example puts
most of the wait before noVNC could present the update.

### Comparing framebuffer pixels and alternating buffers on two CPUs

I alternated TigerVNC's automatic and always-on framebuffer comparison in
one two-CPU guest. The test verified the applied setting before each sweep
and compared four warm Chrome sweeps per mode. The preview uses Tight
compression level zero, where automatic mode ordinarily skips this
comparison. Always-on comparison cut median traffic from 2.63 to 0.63 MB per
sweep. It increased median icon poses from 25.5 to 28 and increased the
median longest pause between poses from 309 to 328 ms. The largest pause
rose from 384 to 783 ms. The experimental preview uses automatic comparison.
[TigerVNC comparison settings](https://manpages.debian.org/trixie/tigervnc-standalone-server/Xtigervnc.1.en.html#CompareFB),
[TigerVNC comparison implementation](https://github.com/TigerVNC/tigervnc/blob/v1.15.0/common/rfb/ComparingUpdateTracker.cxx#L106-L151)

In a separate comparison without timing probes, I tested two alternating Cairo
buffers on two CPUs, using four warm Chrome sweeps per snapshot. The median
icon pose count fell from 23.5 to 18.5. The median longest pause rose from 283
to 485 ms, and the worst pause rose from 300 to 1,034 ms. Both snapshots kept
the icon visible and opened the Clock context menu. The two-CPU preview uses
one buffer.

### Comparing the next Unkernel release

I captured a two-CPU snapshot of the same r10 disk with Unkernel
`0.2.0-261128-df6d726`. The existing preview uses `0.2.0-261127-3b71fa5`.
Both builds used the same GTK animation, TigerVNC settings, shared browser
transport, and guest shared device. Chrome ran eight warm sweeps per build
across both launch orders. [Unkernel release](https://github.com/pithings/unkernel/releases/tag/v0.2.0-261128-df6d726)

| Chrome result | Pinned release | Newer release |
| --- | ---: | ---: |
| Median visible icon poses | 24.5 | 23.5 |
| Median of the largest step per sweep | 16.1 px | 13.3 px |
| Median longest pause between poses | 309 ms | 299 ms |
| Worst measured pause | 533 ms | 385 ms |
| Median warm Clock context-menu latency | 443 ms | 391 ms |

The median longest pause favored the newer release in the first order and
the pinned release in the reverse order. The longest individual pause was
smaller with the newer release across the eight measured sweeps. All runs
kept the icon visible and switched back to the GIF. These results compare
complete distributions and do not isolate a particular kernel change.

Firefox ran four warm sweeps per build with 33 ms hover spacing. The newer
release increased median visible poses from 17.5 to 19.5 and cut the median
longest pause from 377 to 332 ms. The largest step per sweep was about 21 px
at the median on both builds. The worst measured pause increased from 450
to 512 ms. Three warm Clock context-menu opens per build had medians of
540 and 757 ms, respectively. Both versions kept the icon visible and
returned to the GIF. The newer runtime is available alongside the existing
two-CPU preview for local comparison.

The newer runtime also passed the Chrome integration for shelf visibility,
the Clock calendar, eleven pins, keyboard exit, reset, and reentering after
the GIF switch. The comparison uses the existing r10 disk image. The regular
site now serves the newer runtime with the one-CPU snapshot under the r11 URL.

On the site's one-CPU message transport, Chrome ran eight warm sweeps per
release in both launch orders. The newer release reduced the median longest
pause from 417 to 367 ms, increased the worst observed pause from 550 to
583 ms, and increased median visible poses from 18 to 19.5. The warm Clock
menu median increased from 428 to 528 ms.

In four warm Firefox sweeps per release on one CPU, the median longest pause
fell from 483 to 382 ms and median visible poses rose from 12.5 to 17. The
worst measured pause fell from 522 to 415 ms. The median of each sweep's largest
step rose from 19.3 to 21.0 pixels. The warm Clock menu median was 529 ms on
the pinned runtime and 538 ms on the newer one. Both kept the icon visible
and returned to the GIF.

The local r11 website passed the static checks, all eighteen Chrome browser
checks, and the Chrome live guest test. A separate Firefox run against the
regular URL passed shelf visibility, hover and drag timing, the Clock context
menu, and the GIF switch. Across four warm sweeps of the full shelf region,
the median was 27 clear changes and a 236 ms longest pause. One of the three
warm Clock opens took 2.1 seconds; the other two took 693 and 642 ms.

### Sending native shelf drawing operations to the browser

The shelf draw runs the same Cairo operations against different surfaces.
I measured the renderer in the r11 ARM64 guest with an eleven-item fixture,
alternating the order of surface types across three passes. The measurement
starts with the computed geometry and includes finishing the selected
surface. It excludes X11 presentation, transport, and browser decode. For
the SVG reference trial, cached icon surfaces have their own image IDs.
Hover effects can still supply a new temporary image to the SVG backend.
[Cairo script surfaces](https://www.cairographics.org/manual/cairo-Script-Surfaces.html),
[Cairo SVG surfaces](https://www.cairographics.org/manual/cairo-SVG-Surfaces.html)

| Surface | Median guest thread CPU per frame | Typical serialized payload |
| --- | ---: | ---: |
| Image, including clear | 26.9 ms | — |
| In-memory recording | 11.2 ms | — |
| CairoScript | 279.5 ms | 82 kB |
| SVG with references to cached icons | 26.3 ms | 6.9 kB |
| SVG with embedded image data | 75.7 ms | 43 kB |

The recording surface stores drawing operations without transferring them.
The SVG using cached icons costs nearly the same guest CPU as the image
surface in this fixture. It may still save time by routing the resulting
shelf frame around compositing and JPEG encoding in the guest.

Reusing a CairoScript device across all frames reduced the fixture median
to 235 ms of guest CPU. Reusing the device and its drawing surface together
gave 243 ms. Both continued to emit about 82 kB per frame, so the restart of
the device per frame accounted for only part of the cost.

The live SVG prototype runs the real GTK Docking process. Docking sends
its shelf frames and icon image references over a separate guest socket.
The browser paints those frames in a transparent canvas aligned with the
VNC canvas. TigerVNC still supplies the wallpaper and ordinary GTK windows
and receives pointer and keyboard input. Cairo uses the same geometry,
theme, drag state, and hover animations as the ordinary draw path.

I then cached the Cairo image of an icon at each reused highlight level.
The cached output matched the original Cairo image pixel for pixel at four
sampled levels. In the live Chrome comparison, median shelf encoding time
fell from 34.2 to 22.7 ms of guest thread CPU and mean SVG stream traffic per
frame fell from 7.1 to 4.7 kB. The browser's median time from starting image
setup through painting was 6.6 ms. Every frame received in these Chrome
sessions was presented.

| Chrome, four warm sweeps per build | Regular r11 | SVG with cached highlights |
| --- | ---: | ---: |
| Median visible icon poses | 20 | 23.5 |
| Median of the largest step per sweep | 18.4 px | 10.6 px |
| Median longest pause between poses | 434 ms | 417 ms |
| Worst measured pause | 483 ms | 517 ms |
| Median first visible change on an isolated warm hover entry | 399 ms | 187 ms |

The isolated hover entry starts in an already running guest. An earlier
uncached SVG comparison reduced this delay from 380 to 157 ms, but raised
the median longest pause during sweeping from 392 to 433 ms. These trials
use separate restores. The warmed Clock context-menu median in the cached
trial rose from 464 to 492 ms. The SVG canvas stayed aligned with the
native desktop in Chrome, and the icon stayed visible throughout the sweeps.

| Firefox, four warm sweeps per build | Regular r11 | SVG with cached highlights |
| --- | ---: | ---: |
| Median visible icon poses | 15.5 | 22 |
| Median of the largest step per sweep | 20.6 px | 12.4 px |
| Median longest pause between poses | 550 ms | 371 ms |
| Worst measured pause | 683 ms | 589 ms |
| Median first visible change on an isolated warm hover entry | 603 ms | 166 ms |

Both Firefox runs used 33 ms hover spacing. The SVG stream used 27 ms of
guest thread CPU per frame at the median and Firefox painted it in 8 ms
after starting image setup. The overlay and underlying canvas aligned
within one CSS pixel, and the icon remained visible. Firefox opened the
native Clock context menu and returned to the GIF on both paths. Warm
Clock menu medians were 495 ms on r11 and 587 ms with SVG.

The Chrome integration also checked eleven real pins, the Clock calendar,
keyboard exit, reset, and the GIF switch. Returning to the GIF removed both
canvases and stopped the guest. I visually checked the combined desktop and
shelf at the default bottom edge. The prototype's separate SVG canvas is
above the VNC canvas. Its stacking with overlapping native windows still
needs validation, so the local SVG URL is experimental.

### Timing and stacking the browser-painted shelf

I aligned the browser and guest clocks within 0.6 ms and traced four warm
Chrome sweeps of the cached SVG shelf. Each 3.6-second sweep showed 20–26
distinct Firefox icon poses. GTK handled 17–18 motion callbacks and rendered
32–36 SVG frames. The median time inside the motion callback through geometry
and input-region updates was 29 ms. The SVG renderer took 48 ms of elapsed
time at the median, including serialization and delivery to the guest socket.

Several relatively long gaps in the tracked icon still contained shelf frames
as the pointer moved away from that icon. One 467 ms gap included only two
displayed SVG frames, 410 ms apart. Chrome sent 21 pointer packets and GTK
handled one motion callback during that gap. The first frame completed in the
browser at 53 ms. The next GTK draw started at 359 ms and reached the browser
at 463 ms. This trace places much of that gap before the next GTK draw.

A real opaque GTK popup reproduced the overlay stacking problem. The VNC
pixel above the Firefox icon was magenta while the final browser pixel still
showed the icon. I added an X11 observer that tracks visible windows above
the dock and sends their coverage rectangles to the browser. The browser
cuts out that area from the SVG shelf so VNC supplies the actual popup.
A native Xvfb check passed mapping, movement, lowering, raising, and
destruction of the popup. [X11 QueryTree and structure events](https://www.x.org/releases/X11R7.7/doc/xproto/x11protocol.html)

Initially the coverage update arrived with the next shelf draw. That could
leave the old mask visible after the popup moved. The updated stream sends
coverage independently so the browser can repaint the last decoded shelf
image immediately. Chrome's composited test pixel became the same magenta
as the VNC pixel when the opaque popup covered the icon. After moving the
popup away, the displayed pixel returned to the exact original icon color.
The approach treats each coverage rectangle as opaque. Translucent windows
still need correct blending with the shelf beneath them.

A separate Chrome sample at the test pixel showed the mask arrive 50 ms
before VNC painted the popup. The mask and VNC update coincided within the
sampling interval when the popup moved away. The two streams can still show
an intermediate frame during the handoff.

Firefox also showed the opaque popup through the shelf and restored the
icon after the popup moved. The Firefox test checked the VNC pixel and shelf
alpha at the same screen coordinate, and verified removal of the overlay
when switching back to the GIF.

I tested serving motion-triggered shelf frames from a one-shot GLib idle
callback while SVG painting was active. This reuses Docking's normal draw
logic and leaves other redraws on GTK's frame clock. Chrome used eight warm
sweeps per mode across both launch orders.

| Chrome | GTK frame clock | Motion draw from GLib idle |
| --- | ---: | ---: |
| Median visible icon poses | 21 | 25 |
| Median of the largest step per sweep | 14.2 px | 16.0 px |
| Median longest pause between poses | 492 ms | 360 ms |
| Worst measured pause | 817 ms | 616 ms |
| Median first visible change on an isolated warm hover entry | 200 ms | 166 ms |
| Median warm Clock context-menu open | 567 ms | 623 ms |

The second Chrome run also counted every displayed SVG frame during the
sweeps. The four warm sweeps displayed 31–32 frames with the GTK clock and
39–43 frames with idle scheduling. The median longest time between displayed
SVG frames fell from 302 to 290 ms. That metric also counts frames where the
sampled icon stayed in the same pose.

Firefox used four warm sweeps and 33 ms hover spacing per mode. Idle
scheduling increased the median longest pause between poses from 441 to
583 ms and the worst measured pause from 566 to 961 ms. Median visible poses
were 18.5 with the GTK frame clock and 18 with the idle callback. The
stack-aware preview uses the GTK frame clock. The idle comparison remains
available as a separate Chrome trial.

Both Chrome variants passed the live test for eleven pins, Clock calendar,
keyboard exit, reset, and switching to the GIF and back to a fresh guest.

### Delivering the latest hover position at draw time

I sent unpressed hover positions over the shelf's existing guest socket and
called Docking's existing hover handler. VNC continued to receive the
original pointer events and handle clicks, drags, and keyboard input. The
first version handled motion from the socket callback. Chrome ran 205 direct
hover callbacks and received 168 SVG frames over the session. The native
trial ran 83 hover callbacks and received 238 SVG frames. The extra geometry
work produced fewer visible icon poses and larger steps.

The next version stored the latest position and applied it before a GTK
draw. Chrome handled 81 of the 406 socket packets and received 250 SVG
frames. Its longest pose pause per sweep fell from a median of 517 ms to
376 ms in the first comparison, which used separate restores.

I then alternated the routes in one running guest, with four warm sweeps per
route. The native routes vary the browser's mousemove spacing. The direct
route uses the default VNC spacing and coalesces positions before the draw.

| Chrome | Default native | Coalesced direct | Native at 33 ms |
| --- | ---: | ---: | ---: |
| Median visible icon poses | 22 | 22 | 23.5 |
| Median of the largest step per sweep | 12.4 px | 12.6 px | 11.9 px |
| Median longest pause between poses | 642 ms | 359 ms | 459 ms |
| Worst measured pause | 723 ms | 501 ms | 467 ms |
| Median first visible change on an isolated warm hover entry | 145 ms | 283 ms | 201 ms |
| Median displayed shelf frames per sweep | 31 | 32 | 31 |

| Firefox | Default native | Coalesced direct | Native at 50 ms |
| --- | ---: | ---: | ---: |
| Median visible icon poses | 18.5 | 20.5 | 19.5 |
| Median of the largest step per sweep | 13.5 px | 13.4 px | 12.7 px |
| Median longest pause between poses | 585 ms | 372 ms | 398 ms |
| Worst measured pause | 687 ms | 500 ms | 845 ms |
| Median first visible change on an isolated warm hover entry | 154 ms | 288 ms | 211 ms |
| Median displayed shelf frames per sweep | 29 | 27 | 29 |

Coalescing changed when the shelf followed the pointer during a sweep. The
total number of displayed frames was similar, and a single warm entry took
longer. All sweeps passed the icon-visibility check. Continued motion and
the first response therefore need separate checks.

### Keeping the native route for the first movement

I also delayed the switch to coalescing until 80 ms of sustained motion,
then restored normal hover after 130 ms without a move. The second run
alternated default native hover, coalescing from the first motion, and the
delayed switch, again with four warm sweeps per route.

| Browser and measurement | Default native | Coalesced direct | Delayed switch |
| --- | ---: | ---: | ---: |
| Chrome median longest pose pause | 534 ms | 409 ms | 500 ms |
| Chrome median isolated hover entry | 223 ms | 255 ms | 176 ms |
| Firefox median longest pose pause | 468 ms | 531 ms | 584 ms |
| Firefox median isolated hover entry | 169 ms | 310 ms | 151 ms |

Across both runs, with eight warm sweeps per route, Chrome's median longest
pose pause was 559 ms for default native hover and 385 ms for coalescing.
Its worst measured pause was 983 ms and 501 ms respectively. In Firefox the
two medians were 479 and 471 ms, and the worst pause increased from 687 ms to
1,039 ms. The coalesced route is an optional local trial. The delayed switch
improved isolated entry in the second run and gave up some of the continuous
motion benefit in Chrome.

### Hover outside native popups

The Chrome click test exposed a separate issue. The native Clock calendar
opened, then the coalesced route stopped across the entire shelf because a
calendar or tooltip covered some of the dock window. The browser and guest
now check whether the pointer itself is covered. GTK still handles pointer
grabs. Chrome verified that the native calendar opened and that the
coalesced handler resumed while the pointer moved outside the calendar.
The same test checked shelf visibility, eleven pins, keyboard exit, reset,
and switching between the GIF and a fresh live guest.

I retested the corrected snapshot with four warm sweeps per route in the
same session. In Chrome the median longest pose pause fell from 542 ms to
442 ms, while the median isolated entry went from 209 ms to 285 ms and
the median largest pose step from 10.5 to 12.7 pixels. The sweep displayed
32 and 34 shelf frames at the median. All 528 SVG frames received during
the session were displayed. The median longest gap between any two
displayed shelf frames was 245 ms with native hover and 299 ms with direct
hover. Tracking the affected icon and tracking the complete shelf frame
stream give different measurements.

Firefox's median longest pose pause fell from 507 ms to 433 ms. The median
single-entry response went from 178 ms to 312 ms, and the median largest pose
step fell from 14.5 to 12.8 pixels. The sweep displayed 29 and 30 shelf frames
at the median. Firefox also verified coalesced hover outside the native
calendar and returned to the GIF without a guest canvas.

I tested spacing VNC's unpressed motion packets by 85 ms while the
coalesced route continued to send directly to Docking. In four warm Chrome
sweeps per route in the same guest, the median longest pause was 409 ms
with the ordinary VNC spacing and 459 ms with 85 ms spacing. The worst
pause rose from 533 to 624 ms. The paced route displayed more shelf frames
and had a smaller largest icon step at the median, but its longer pauses
made it a poor fit for the reported lag.

### Waiting for GTK to draw after a direct hover packet

I tagged the actual GTK draw with guest monotonic and thread CPU times,
including direct hover receipt, layout, decoration and icon drawing, and
SVG serialization. Over four warm Chrome sweeps per route, GTK's draw
began 26 ms after the first pending direct packet at the median and 105 ms
at the 90th percentile. The maximum was 167 ms. The newest position in
that same draw had been waiting 8 ms at the median because later packets
overwrote earlier ones.

Applying direct hover took 18 ms elapsed and 16 ms of Docking thread CPU
at the median. The longest measured application took 149 ms elapsed.
Icon drawing and finishing SVG each used 8 ms of thread CPU at the median.
The complete direct draw took 61 ms elapsed at the median and 101 ms at
the 90th percentile. No recorded draw skipped SVG encoding because a
prior frame was still waiting to send.

One 438 ms gap between displayed frames included 278 ms between the
previous encoding and the next draw, then 140 ms inside the draw. A
different 370 ms gap included 148 ms between direct packet receipt and draw
start. So this build had stalls both before and inside the GTK callback.

I then ran direct hover with an idle callback in the same guest and
alternated it with coalescing on GTK's frame clock. The time from first
pending motion to draw start fell from 22 to 2 ms at the median and from
110 to 30 ms at the 90th percentile. The median draw itself increased from
61 to 79 ms elapsed. Applying the motion position used 20 ms of thread CPU
at the median with idle scheduling and 8 ms with the clock when counting
all draws, including draws that had no position to apply.

The median longest visible pause increased from 413 to 584 ms, and the
worst observed pause increased from 550 to 1,150 ms. The median first
isolated hover improved from 288 to 209 ms. The preview keeps the frame
clock for coalesced hover.

### Separating the browser link from the guest CPU count

I captured the same instrumented Docking guest with two CPUs and restored it
on the isolated local site. Both guest CPU counts used the shared browser
transport there. The two-CPU snapshot includes the shared-memory device
required for restore. The initial capture lacked this device and was
recaptured. Chrome ran four warm sweeps per CPU count and hover route.

| Chrome with coalesced hover | One guest CPU | Two guest CPUs |
| --- | ---: | ---: |
| Median displayed shelf frames per sweep | 31 | 47.5 |
| Median visible icon poses | 22 | 31.5 |
| Median of the largest step per sweep | 11.7 px | 10.0 px |
| Median longest pause between poses | 416 ms | 332 ms |
| Worst measured pose pause | 616 ms | 349 ms |
| Median longest pause between displayed shelf frames | 348 ms | 319 ms |
| Median first visible change on an isolated warm hover entry | 265 ms | 224 ms |

Aligning the guest and browser clocks to within 0.5 ms let me follow the
latest pointer packet that each draw consumed. From browser write until
the guest's socket callback, the median was 19 ms with one CPU and 23 ms
with two. For frames with a pointer position to apply, the median draw
took 91 ms with one CPU and 54 ms with two. Time from the end of encoding
to display fell from 17 to 14 ms. The faster draw accounted for most of
the improvement in that packet's path.

The remaining gaps still include time waiting for GTK to begin a draw. The
two-CPU run's longest shelf gap was 332 ms. Chrome sent seven hover packets
in that interval. The first pending packet waited 255 ms for the draw, and
the newest position was already in the guest 8 ms before GTK began drawing.

The exact two-CPU Chrome preview passed the eleven-pin, shelf visibility,
Clock, keyboard exit, reset, and GIF integration checks. Firefox also opened
the Clock popup, continued coalesced hover outside it, and returned to the
GIF with both canvases removed.

| Firefox with coalesced hover | One guest CPU | Two guest CPUs |
| --- | ---: | ---: |
| Median displayed shelf frames per sweep | 28 | 38 |
| Median visible icon poses | 19.5 | 21.5 |
| Median of the largest step per sweep | 13.6 px | 12.9 px |
| Median longest pause between poses | 462 ms | 450 ms |
| Worst measured pose pause | 566 ms | 521 ms |
| Median first visible change on an isolated warm hover entry | 267 ms | 237 ms |

The two-CPU Firefox run displayed more frames. The longest pause inside
each sweep moved less than it did in Chrome.

I also tried a 45 ms fallback on the same two-CPU guest. It kept GTK's
normal draw request and scheduled a one-shot callback for pending hover.
An earlier GTK draw cancelled the fallback. Across four warm Chrome sweeps,
the callback started 19 of 183 shelf frames. Median longest pose pauses
went from 453 ms to 408 ms, while the worst observed pause rose from 466 ms
to 532 ms and the median largest step rose from 10.2 to 12.9 pixels. The
worst delay from receipt to draw grew from 267 ms to 315 ms. Some of the
long waits held up the fallback on the same GTK loop. The two-CPU preview
uses GTK's normal frame clock.

### Reusing geometry for an exact pointer position

The two-CPU preview can reuse Docking's complete geometry for an integer
pointer position when the bottom shelf is centered and its zoom has
settled. The cache retains one shelf configuration and uses the exact GTK
pointer coordinate. Its inputs include the window size, theme, spacing,
zoom, and each visible item's identity, order, and animated width. GTK
continues to calculate geometry for transitions, insertion gaps, and
other configurations.

A check inside the captured ARM64 guest compared cached and uncached frames
at 81 positions and after changes to item order, individual widths, zoom
eligibility, the theme, and edge spacing. It also verified that the cache
stays out of the path for an insertion gap, a fractional position, and
in-progress zoom. The check recorded 84 hits without changing the frames.

| Four warm sweeps in the same running guest | Standard | Exact position cache |
| --- | ---: | ---: |
| Chrome median longest pose pause | 442 ms | 392 ms |
| Chrome worst pose pause | 701 ms | 465 ms |
| Chrome median displayed shelf frames per sweep | 50 | 50 |
| Firefox median longest pose pause | 435 ms | 428 ms |
| Firefox worst pose pause | 578 ms | 455 ms |
| Firefox median displayed shelf frames per sweep | 40 | 41.5 |

Chrome reused 55 of 133 eligible frames. The median elapsed time inside
hover handling across its draws fell from 14.6 to 3.2 ms. Firefox reused
36 of 115 eligible frames. The cache reduced work when the pointer returned
to a visited position. It had a smaller effect on overall visible motion.

### Drawing intermediate positions between actual Docking frames

For the default shelf, Cairo emits the shelf paths followed by its real
icon images and their affine transforms. The browser prototype reuses those
decoded images and draws their transforms on the overlay canvas. It can
interpolate from the last displayed icon positions to the newly received
ones. The full native SVG is used for frames whose drawing structure cannot
be split in this way. Pointer press ends the interpolation and displays the
latest received pose before native input proceeds. The prototype honors the
browser's reduced-motion preference.

I alternated the unmodified SVG path, image replay at the exact received
positions, and replay with interpolation inside a single two-CPU Chrome
session with geometry caching enabled. The unanimated image replay was
compared with the original Cairo SVG at the same pose. The largest channel
difference in the sampled frame was 2 of 255, with none of the 12,798
occupied pixels differing by more than 10 in any channel.

| Chrome, four warm sweeps per mode | Full SVG | Image replay | Interpolated replay |
| --- | ---: | ---: | ---: |
| Median distinct visible icon poses | 38 | 36 | 66.5 |
| Median of the largest icon step per sweep | 9.9 px | 8.2 px | 5.3 px |
| Median longest pause between poses | 416 ms | 341 ms | 383 ms |
| Worst measured pose pause | 549 ms | 378 ms | 477 ms |
| Median first visible change on an isolated warm hover | 191 ms | 241 ms | 253 ms |
| Median received shelf frames per sweep | 55 | 54 | 47.5 |
| Median browser paints per sweep | 55 | 54 | 185 |

Interpolation broke larger changes into smaller steps. It increased the
lag of an isolated hover in this run, while image replay at the received
positions gave the shortest pauses. The guest still defines the endpoint
of each transition, including when frame delivery stalls.

| Firefox, four warm sweeps per mode | Full SVG | Image replay | Interpolated replay |
| --- | ---: | ---: | ---: |
| Median distinct visible icon poses | 22 | 20.5 | 23 |
| Median of the largest icon step per sweep | 13.8 px | 14.1 px | 14.0 px |
| Median longest pause between poses | 486 ms | 450 ms | 550 ms |
| Worst measured pose pause | 581 ms | 660 ms | 673 ms |
| Median received shelf frames per sweep | 45.5 | 44 | 43.5 |
| Median browser paints per sweep | 45 | 43.5 | 70.5 |

The Firefox image replay differed by an average of 2 levels per channel.
Of 11,773 occupied pixels, 1,477 differed by more than 10 in at least one
channel. The local animated link uses interpolation in Chromium and the
cached Cairo SVG path in Firefox. Its exact Chrome link passed shelf hover,
the real Clock popup, keyboard exit, reset, and GIF switching. Pixel checks
on both resting and zoomed Chrome samples showed a maximum difference of
2 levels per channel from their corresponding native Cairo SVG.

### Sending icon operations directly from the guest renderer

For plain shelf frames, Docking can send its existing icon image references
and affine transforms alongside the Cairo-drawn shelf. This avoids painting
each icon into the Cairo SVG and parsing it back out in the browser. The
guest still computes each position, zoom level, hover highlight, and
rotation. Frames with running indicators, separators, badges, progress,
dragging, or click effects use the complete Cairo SVG.

A check inside the ARM64 guest compared the emitted matrices with a Cairo
context at rest, scaled, and rotated. All matrix components matched within
the check's floating-point tolerance. Chrome alternated the two encoders in
one running two-CPU guest, with geometry caching and interpolation enabled
for both encoders.

| Chrome, four warm sweeps per mode | Cairo SVG icons | Direct icon operations |
| --- | ---: | ---: |
| Median elapsed guest draw | 42.0 ms | 33.3 ms |
| Median elapsed Cairo SVG finishing | 11.9 ms | 6.8 ms |
| Median elapsed browser decode and preparation | 7.9 ms | 7.2 ms |
| Median received shelf frames per sweep | 45.5 | 48 |
| Median distinct visible icon positions | 77 | 71 |
| Median longest pause between positions | 371 ms | 292 ms |
| Worst measured pose pause | 402 ms | 431 ms |
| Median largest icon step per sweep | 4.7 px | 6.0 px |

Direct operations reduced work inside the guest draw. The worst pause and
the largest step still moved in the opposite direction in this sample.

Firefox rebuilt a sampled full Cairo SVG from the same paths and icon
operations. The resulting pixels matched the original across all 11,693
occupied pixels. Its sweep results were mixed. The median longest pause
rose from 470 ms to 533 ms, while the worst dropped from 1,110 ms to 540 ms
in four warm sweeps per mode. The local link enables direct icon operations
in Chromium and uses cached full Cairo frames in Firefox.

The direct-operations link passed Chrome's real Clock calendar, hover
outside the calendar, keyboard exit, reset, and GIF checks. The exact
Chrome build skips direct operations during active click effects, keeping
that transient paint on the full Cairo path.

### Varying the interpolation time with the size of the move

I compared the fixed 64 ms transition with a duration based on the largest
movement of an icon corner. The adaptive path uses 36–108 ms, displays
changes below one pixel immediately, and still settles on the exact frame
when the user presses a button. Both Chrome modes used direct icon
operations, the geometry cache, and the same running two-CPU guest.

| Chrome, four warm sweeps per mode | Fixed duration | Adaptive duration |
| --- | ---: | ---: |
| Median of the largest steps per sweep | 5.9 px | 5.1 px |
| Median longest pause between positions | 428 ms | 352 ms |
| Worst measured pose pause | 701 ms | 460 ms |
| Median distinct visible icon positions | 71 | 66 |
| Median received shelf frames per sweep | 47 | 47.5 |
| Median browser paints per sweep | 182 | 177.5 |
| Median first visible change on an isolated warm hover | 238 ms | 249 ms |

The adaptive trial had smaller steps and shorter longest pauses in this
run. Several pauses remained visible.

### Animating Firefox's SVG transforms directly

The Firefox trial draws Cairo's original shelf background on the canvas
and places its real icon images in a browser SVG layer. The browser
animates the same affine transforms with Web Animations. The layer
masks the areas covered by native GTK windows, finishes the animation
when the user presses a button, and removes itself at the GIF switch.
The trial falls back to the complete Cairo frame when it cannot split
the drawing, and honors the browser's reduced-motion preference.

I alternated complete Cairo frames and SVG animation in one Firefox
session. Both modes sampled the center and height of the Firefox icon
from its browser-applied transform. These are samples of the animation
state alongside paint, so they use a different sampling method from the
earlier comparisons based on the orange pixels in the icon.

| Firefox, four warm sweeps per mode | Full Cairo SVG | Inline SVG animation |
| --- | ---: | ---: |
| Median distinct icon positions | 22.5 | 30.5 |
| Median of the largest steps per sweep | 14.6 px | 9.1 px |
| Median longest pause between positions | 578 ms | 546 ms |
| Worst measured pose pause | 736 ms | 622 ms |
| Median received shelf frames per sweep | 45 | 45.5 |
| Median first visible change on an isolated warm hover | 227 ms | 246 ms |

The exact inline SVG URL showed motion, opened the native Clock calendar,
continued hover beside it, and removed both layers on returning to the
GIF. The resting Firefox icon area differed by a mean of 2.2–2.4 levels
per color channel between screenshots of the two paths. Both screenshots
contained the full icon.

I also paired the two guest encoders while keeping Firefox's SVG
presentation enabled in both modes. Direct icon operations raised the
median received frames from 42 to 45.5. Median longest pauses were almost
the same at 577 ms with full Cairo and 578 ms with direct operations. The
largest steps were 8.8 and 8.6 pixels. The exact Firefox URL uses the full
Cairo encoder and avoids depending on that small frame-count gain.

I also alternated ordinary VNC hover and the direct hover pipe while
keeping the same Firefox SVG presentation and full Cairo encoder. Median
longest pauses were 532 ms with VNC hover and 511 ms with direct hover.
Direct hover also increased median distinct positions from 30 to 33.5 and
the median largest step from 8.5 to 9.4 pixels. It was slower to show the
first isolated change. The live Firefox preview uses direct hover.

With SVG animation enabled, I also spaced the direct pointer writes by
25, 45, or 72 ms. Across four warm sweeps per interval, the median packet
counts were 139, 79, and 50. The median longest pauses were 495, 479, and
589 ms respectively. The 25 ms trial reduced the largest steps and the
first response but increased packet traffic. The live preview uses 45 ms
for sustained motion.

The shared local URL selects the adaptive canvas presentation with direct
icon operations in Chrome and the inline SVG presentation with full Cairo
frames in Firefox. Firefox screenshots confirmed that a native GTK popup
covered the SVG icons and that moving the popup revealed them. The exact
URL also passed Clock, hover, and GIF switching checks in both browsers.

### Timing the GTK event loop while a pointer position is queued

I instrumented the guest's default GLib poll function and the frame clock's
`before-paint` signal. I also tried using a GTK tick callback during a burst
of direct hover input, with frames still drawn by GTK. Both benchmark modes
carried the same poll instrumentation. [GLib poll hook](https://docs.gtk.org/glib/method.MainContext.set_poll_func.html), [GDK frame clock](https://docs.gtk.org/gdk3/class.FrameClock.html)

| Four warm sweeps per mode | Default draw | Tick during hover |
| --- | ---: | ---: |
| Chrome median longest pose pause | 335 ms | 374 ms |
| Chrome worst pose pause | 427 ms | 483 ms |
| Firefox median longest pose pause | 544 ms | 451 ms |
| Firefox worst pose pause | 580 ms | 641 ms |
| Chrome p90 first queued packet to draw | 147 ms | 151 ms |
| Firefox p90 first queued packet to draw | 133 ms | 141 ms |

In Chrome's longest queue delay, the first packet was pending for 381 ms.
The GTK thread used 25 ms of CPU and the instrumented GLib poll calls
accounted for about 1 ms. In a Firefox sample, the corresponding figures
were 229, 47, and 6 ms. Most of each wait fell outside the GLib polling
calls. Maintaining clock ticks did not reduce the measured queue delay
at the 90th percentile, so the shared preview uses the standard draw path.

### Finding the X11 call that holds up hover

A separate guest process sampled the Docking main thread at a median
interval of 16.8 ms. In several long gaps, the sampler continued to run
while Docking slept in `ppoll`. That wait was outside the GLib main-loop
poll calls measured above. A follow-up sampled the Python stack during
those waits. Fifteen of the 18 stack samples with hover input queued were
in `PreviewPopup._release_dock_autohide_if_needed`. Some waited for the
root pointer position and others for the dock window position. The other
three samples were the live-pointer check in the X11 leave handler.

The demo has dock autohide disabled. Its hover controller was still
scheduling a hide timer when moving between items with a hidden thumbnail
preview. The expired timer reached the pointer probe even though the
autohide controller could do nothing with the result. Docking now cancels
pending hide work for a hidden popup and bypasses the pointer probe when
autohide is off. Visible previews and active autohide still use the
existing hide and pointer policy.

The change passed 98 focused preview, hover, autohide, and X11 tests,
the 60 GTK preview visual checks, and the independent Python 3.14 smoke
suite. Ruff and the targeted `ty` check passed.

I toggled the change in one running guest for each browser. Chrome used
the same direct icon operations and adaptive animation in both modes.

| Chrome, four warm sweeps per mode | Before preview fix | After preview fix |
| --- | ---: | ---: |
| p90 first queued input to draw | 127 ms | 19 ms |
| Longest queued-input wait | 482 ms | 120 ms |
| Median longest pause between icon positions | 413 ms | 336 ms |
| Worst measured pose pause | 587 ms | 407 ms |
| Median received shelf frames per sweep | 49 | 53.5 |

The main gain was in the queue between incoming motion and GTK drawing.
The fixed Chrome route still had a 402 ms gap between received frames.
The next frame's first pending position had only been waiting for 15 ms
when GTK started drawing, so this gap had a different timing signature.

| Firefox, four warm sweeps per mode | Before preview fix | After preview fix |
| --- | ---: | ---: |
| Median received shelf frames per sweep | 42 | 50.5 |
| Median distinct icon positions | 31.5 | 34 |
| Median of the largest icon step per sweep | 10.1 px | 8.1 px |
| Median longest pause between icon positions | 566 ms | 556 ms |
| Worst measured pose pause | 656 ms | 894 ms |

Firefox presented more genuine shelf updates. The improvement in frame
count did not carry through to the tail of visible motion pauses in this
small sample.

### Skipping reservation refreshes on applet repaint

I matched each direct browser write to the GTK callback that read it,
including writes read in the same batch. Clock alignment uncertainty was
0.2 ms. Across four warm Chrome sweeps, median write-to-read time was 64 ms,
the 90th percentile was 136 ms, and the maximum was 365 ms. This interval
includes guest callback dispatch. In the longest displayed frame gap (320 ms),
the browser logged 15 motion events. The first five direct writes reached the
GTK callback together, 216 ms after the first write. A guest stack sample
from the gap showed a Hydration applet refresh calling `set_struts` and
blocking in `_monitor_snapshot`. Other stack samples caught the X11 leave
handler querying the live pointer.

Model-driven reservation refreshes now compare the rounded resting span
before querying the monitor. Visual updates still run, and a width change
still refreshes the reservation. Monitor, scale, work area, and settings
changes continue to request a full refresh through placement.

| Chrome, four warm sweeps per mode | Before | After |
| --- | ---: | ---: |
| p90 from first queued pointer to GTK draw | 16 ms | 17 ms |
| Longest queued pointer to GTK draw | 110 ms | 45 ms |
| Median distinct icon positions per sweep | 76 | 73.5 |
| Median longest visible motion pause per sweep | 396 ms | 462 ms |
| Worst visible motion pause | 561 ms | 517 ms |

The reservation change removes a synchronous query from a frequent code path.
The Chrome run still had extended gaps between frames with little time spent
waiting in the GTK draw queue. The longest displayed-frame gap was 549 ms,
with its first queued pointer waiting 37 ms for draw.

| Firefox, four warm sweeps per mode | Before | After |
| --- | ---: | ---: |
| Median distinct icon positions per sweep | 30.5 | 31.5 |
| Median of the largest step per sweep | 8.9 px | 7.5 px |
| Median longest visible motion pause per sweep | 600 ms | 584 ms |
| Worst visible motion pause | 634 ms | 628 ms |

The placement change passed 262 targeted tests and three native X11 visual
cases in Metacity (bottom, left, and bottom with gap). Firefox continued to
display the native calendar above the browser-painted shelf during hover and
returned to the GIF. Visible-motion measurements were mixed across browsers.

### Testing asynchronous X11 pointer checks on leave

The browser guest trial sends `QueryPointer` against the dock's X11 window
and lets GLib process the reply through the existing XCB socket watcher.
Coordinates in the reply are relative to the dock, so this also removes the
separate window-origin query. An inside enter or motion cancels an outstanding
leave check. A private Xvfb test verified inside and outside coordinates and
cancellation.

| Four warm sweeps per mode | Synchronous | Asynchronous |
| --- | ---: | ---: |
| Chrome median longest visible motion pause | 310 ms | 382 ms |
| Chrome worst visible motion pause | 358 ms | 1,317 ms |
| Chrome longest queued pointer to GTK draw | 103 ms | 59 ms |
| Firefox median longest visible motion pause | 548 ms | 533 ms |
| Firefox worst visible motion pause | 597 ms | 879 ms |

The asynchronous leave variant remains an isolated trial. In the longest
Chrome displayed-frame gap (1,340 ms), the guest read 29 position packets
before showing the next shelf pose. The first queued position waited 59 ms
for GTK draw, and most of the gap happened before the first callback recorded it.

### Comparing Docking with a second guest socket during a freeze

A separate guest process received one-byte probes over the same raw vsock
API during four Chrome sweeps. The browser recorded the guest's receive
timestamp on both connections. Clock alignment uncertainty was 0.3 ms.

| Time from a browser write to guest receipt | Median | p90 | Maximum |
| --- | ---: | ---: | ---: |
| Docking's GTK callback | 65.6 ms | 130 ms | 251.9 ms |
| Independent guest socket process | 2.8 ms | 10.5 ms | 39.7 ms |

During a 400 ms displayed-frame gap, five probes arrived in 0–3 ms. Docking
read several pointer writes as one batch after a wait of up to 252 ms.
The stack sampler again caught an applet notification in
`set_struts` → `_monitor_snapshot` during the gap. That pause was specific
to Docking's GTK callback path even though both paths used the same runtime
and browser worker.

With the reservation fix enabled, stack samples no longer showed the
work-area query during the capture. A different 1,173 ms frame gap still
occurred. The independent socket received its probes in 0–4 ms during that
gap. Docking's main thread was runnable in 63 of 67 samples and spent about
891 ms of thread CPU time between the previous frame's SVG encoding and the
next draw. The remaining delay in this sample was predominantly guest-side
work on the GTK thread.

### Reusing X11 pointer-event coordinates for tooltip refreshes

I also sampled Docking while it was running. In that run's longest measured
frame gap (384 ms), two samples showed an applet notification refreshing
hover and calling `window_screen_position` from the tooltip. The independent
socket continued to receive probes within 14 ms during the gap.

Docking now retains the last hover event's X11 window position for model
updates. It clears the position on configure, scale-factor change, and
unrealize so subsequent updates can query the new position if required.
The initial crossing also supplies a position when GTK delivers an enter
event without a following motion event.

| Chrome, four warm sweeps per mode | Before | After |
| --- | ---: | ---: |
| p90 from first queued pointer to GTK draw | 18.4 ms | 17.7 ms |
| Median distinct icon positions per sweep | 82.5 | 76.5 |
| Median longest visible motion pause per sweep | 311 ms | 329 ms |
| Worst visible motion pause | 403 ms | 778 ms |

The longest displayed-frame gap with both fixes was 723 ms. In that
sample, a pointer position had already been queued for 647 ms when GTK
started the next draw.

| Firefox, four warm sweeps per mode | Before | After |
| --- | ---: | ---: |
| Median distinct icon positions per sweep | 28 | 32 |
| Median longest visible motion pause per sweep | 588 ms | 469 ms |
| Worst visible motion pause | 645 ms | 905 ms |

Firefox displayed more distinct positions and resumed movement sooner in a
typical sweep. Chrome saw longer pauses in the same comparison. The Firefox
trial continued to open the native Clock calendar and switch back to the GIF.

The focused pointer, hover, tooltip, reservation, and work-area checks passed
all 388 tests. The local rendering suite had 15 screenshot mismatches. An
untouched `HEAD` checkout reproduced the same 15 cases under the CI GTK
settings on this host.

### Reusing the input frame during applet refreshes

On a model update, Docking computes geometry for the input mask and then
refreshes the hovered item at the same pointer position. The hover refresh
now uses the frame that was just applied to the input mask.

| Four warm sweeps per mode | Before | After |
| --- | ---: | ---: |
| Chrome median longest visible motion pause | 297 ms | 216 ms |
| Chrome worst visible pause | 383 ms | 414 ms |
| Chrome median largest icon step per sweep | 4.9 px | 3.4 px |
| Firefox median longest visible motion pause | 555 ms | 562 ms |
| Firefox worst visible pause | 588 ms | 629 ms |
| Firefox median largest icon step per sweep | 9.6 px | 8.6 px |

Chrome painted a median of 61.5 native frames per sweep after reuse, up
from 57. The number of timed model updates with hover active was too small
and uneven for a separate estimate of the refresh's CPU time.

### Reusing the X11 work area for popup placement

I added, resized, and removed a top panel in a private Metacity session.
GTK's work area reflected changes at 32, 64, and 0 px. The monitor's
`notify::workarea` signal stayed silent. Docking's existing X11 strut tracker
followed all three changes, so popup placement now uses its current bounds
when the monitor's native insets are known. Popups that explicitly use the
dock-inclusive work area still get that area from the configured backend.

In Chrome the median time inside `popup_workarea` fell from 93.7 ms to
3.6 ms across five fallback reads and six cached reads. The median longest
visible pause per sweep rose from 265 ms to 436 ms in the same session,
while the median isolated hover response improved from 274 ms to 252 ms.
The direct lookup timing confirms the eliminated round trip. The small
browser sample showed substantial variability in the other work between frames.

The full UI test suite and targeted X11 and Cinnamon checks passed 2,340
tests with one skip. The native Metacity check confirmed popup bounds after
each of the three live panel changes.

In Firefox, the median longest visible pause per sweep fell from 640 ms to
468 ms and the worst pause fell from 795 ms to 606 ms. The median number of
native shelf frames rose from 45 to 53.5 over 3.6-second sweeps. These runs
alternated the two work-area paths with model-frame reuse enabled throughout.

### Timing the remaining guest and browser work

The next Chrome trace used both changes and logged when each complete shelf
frame reached the browser. Across 189 gaps in four warm sweeps, median time
from SVG encoding to browser receipt was 12.1 ms, with a 19.5 ms p90 and
35.1 ms maximum. Browser frame preparation started immediately after receipt
in these samples and took a median of 7.6 ms.

The longest displayed-frame gap was 261 ms. Docking took 104 ms from the
previous encode to the next draw, then 167 ms to produce the frame. The
browser received it 9 ms after encoding and took 5 ms to present it. The
guest thread had 44 ms of CPU time in each of the two guest intervals and
was sampled sleeping in `futex` six times across them. The longest sampled
garbage collection took 27 ms, outside the largest measured gaps.

A follow-up sampled the exact futex addresses with the same guest. During
the 248, 272, and 330 ms displayed gaps, several waits hit adjacent words
inside CPython's global interpreter lock (`0xa3ee70` and `0xa3ee74`). Of
39 sampled futex waits, 16 used `0xa3ee70` and 20 used `0xa3ee74`.
The guest ARM64 Python executable places both inside `_PyRuntime`. A
two-thread CPU-bound Python control independently found the same GIL
interval field and waited on `0xa3ee70` with the same futex operation.
One stack caught the dock waiting inside Hydration's redraw, and another
caught it while changing a pending tooltip update. These samples identify
interpreter lock contention during warm interaction.

### Removing repeated X11 library discovery from tray polling

In three interpreter-lock samples, the holding thread was the StatusNotifier
tray worker. It was reading the XEmbed selection owner in all three. Two
stacks caught `ctypes.util.find_library("X11")` searching `ldconfig` output
with a Python regular expression. Another captured the same owner query
after library discovery. Docking polls this service every three seconds for
tray state and notification badges, including when the system tray applet
is absent from the shelf.

The tray probe now binds libX11 once with Docking's existing native library
loader. Each poll still reads the current selection owner and closes its X11
connection. A private X11 session verified that the probe saw a replacement
owner and then an empty selection after release. All 179 focused tray tests
passed.

| Native tray probe in an alternating Chrome session | Previous lookup | Cached binding |
| --- | ---: | ---: |
| Sampled polls | 8 | 12 |
| Median wall time | 270 ms | 34 ms |
| Median thread CPU time | 69.8 ms | 5.4 ms |
| Maximum thread CPU time | 120.6 ms | 11.9 ms |
| Median longest visible pause per sweep | 340 ms | 361 ms |

The tray worker used substantially less CPU, while the longest motion pause
in a typical Chrome sweep remained above 300 ms. One cached probe still
took 948 ms of elapsed time with less than 12 ms of thread CPU time.

In Firefox, the median largest icon step fell from 10.6 px to 7.8 px,
while the median longest pause per sweep rose from 461 ms to 499 ms.
The Firefox run verified the native Clock calendar and returned to the GIF.

With the switch interval still at 5 ms, counts at the three traced GIL
addresses fell from 38 of 2,404 main-thread samples to 6 of 2,385. The
follow-up had zero owner samples above the wait threshold. It still logged a
1,069 ms displayed-frame gap where the main thread used 927 ms of CPU before
starting the next draw. A separate raw vsock receiver remained responsive
throughout that gap.

### Testing Python's thread switch interval in the browser guest

With tray library reuse enabled, Chrome alternated 1, 5 and 12 ms switch
intervals inside one guest. Each sweep waited for a painted frame confirming
the new interval. Each column uses four sweeps after one warm-up per setting.

| Visible shelf motion in Chrome | 1 ms | 5 ms | 12 ms |
| --- | ---: | ---: | ---: |
| Median longest pause per sweep | 228 ms | 425 ms | 343 ms |
| Worst pause | 352 ms | 513 ms | 483 ms |
| Median largest icon step | 3.9 px | 4.4 px | 4.5 px |
| Median native frames per sweep | 58.5 | 57.5 | 56 |

The repeat started with 1 ms and alternated 1 and 5 ms in the same guest.
The median longest pause fell from 259 ms to 243 ms and the worst pause
from 530 ms to 304 ms across four warm sweeps per setting. Median largest
icon step fell from 4.7 px to 3.7 px.

Firefox used the same two-setting order. The median longest pause was
521 ms at 5 ms and 528 ms at 1 ms. The worst pause fell from 695 ms to
612 ms, and median native frames fell from 49.5 to 47 per sweep. The results
support using 1 ms in a Chrome trial and give mixed evidence for Firefox.

The exact 1 ms Chrome route passed hover, the native Clock calendar, all
eleven pins, reset, and switching between the GIF and a fresh guest. Its
follow-up trace had a 169 ms worst displayed-frame gap in four warm sweeps.
The larger CPU burst from the earlier trace was absent in this sample. One
slower frame was sampled in `add_image_ref`, called while building a hover
highlight through `effect_surface`. The timing still leaves guest drawing
and frame scheduling as sources of visible pauses.

### Preparing exact hover geometry during snapshot creation

The snapshot builder ran the native geometry builder at all 960 horizontal
positions with the starter layout and full hover zoom. It took 9.7 seconds
offline and added 1.1 MB to the compressed snapshot. Fresh native builds
matched the stored frames at five test points. During live interaction,
Docking reuses those frames while the window size, theme, zoom settings,
and item layout match. It computes current geometry when those inputs change.

| Chrome, four warm sweeps per mode with a 1 ms switch interval | On demand | Prepared |
| --- | ---: | ---: |
| P90 guest hover processing time | 31.3 ms | 10.9 ms |
| P90 guest draw time | 66.4 ms | 49.9 ms |
| Median native frames per sweep | 54 | 62 |
| Median largest icon step per sweep | 4.2 px | 3.6 px |
| Median longest visible pause per sweep | 280 ms | 306 ms |
| Worst visible pause | 314 ms | 387 ms |

Chrome reused 149 prepared frames across the full session. The shorter draw
times and smaller icon steps came with longer pauses in the visible motion
sample, so the prepared geometry remains a comparison build.

### Compositing hover highlights from the original icons in Chrome

Docking already sends the original PNG assets and Cairo transforms to the
browser. In this trial, Docking sent the highlight amount alongside the
transform. Chrome applied that amount to the original pixels on a separate
canvas with additive compositing, then applied the native transform. This
kept the additive blend confined to the icon. Native click effects continued
on the Cairo path. Comparing six highlight amounts on a test icon, including
translucent pixels over dark, light, and green backgrounds, found a maximum
difference of two RGB levels out of 255 from Cairo. The mean channel
difference ranged from 0 to 0.59 levels across those cases.

| Chrome, four warm sweeps per mode | Guest PNG highlights | Browser highlights |
| --- | ---: | ---: |
| New PNGs uploaded during sweeps and entry tests | 19 | 5 |
| P90 guest shelf rendering CPU time | 34.0 ms | 31.4 ms |
| P90 browser decoding and paint | 14.1 ms | 14.6 ms |
| Median longest visible pause per sweep | 277 ms | 293 ms |
| Worst visible pause | 349 ms | 664 ms |
| Median largest icon step | 4.3 px | 4.1 px |

Both modes used the same two-CPU guest, 1 ms thread switch interval, and
cached tray library. The first sweep per setting warmed the caches. Both
completed with hover motion and zero blank samples. Browser highlights reduced
new PNG uploads while the measured visible pauses grew. The existing Chrome
preview keeps the guest PNG highlights.

### Drawing native hover positions between guest frames

The snapshot builder exported Docking's icon positions and shelf width for
each horizontal pointer coordinate. The 960 positions used 134,400 bytes as
32-bit floats. Chrome tested this table in the bottom 24 pixels of the demo
while the latest native frame matched the starter layout and the target shelf
matched its position and width within one and two pixels, respectively. Cairo
still supplied the artwork and GTK still handled pointer input and applets.

| Chrome, four warm sweeps per mode | Received frames with interpolation | Native position table |
| --- | ---: | ---: |
| Median longest pause per sweep | 326 ms | 278 ms |
| Worst pause | 412 ms | 487 ms |
| Median largest icon step | 3.6 px | 5.3 px |
| Median distinct visible icon positions | 81 | 79.5 |

Only 69 of 698 native frames matched the guarded layout throughout the session.
Both modes had zero blank samples. The median pause shortened while larger
jumps appeared. Docking applies a 140 ms slide to changes over two pixels,
including changes from zooming icons under the pointer in a centered dock.
The next trial measures that slide separately during pointer motion.

### Removing the extra slide during hover and smoothing the handoff

When Docking's direct pointer path moves icons without changing their order,
the trial avoids starting new slides. It preserves the slide already in
progress after a reorder. Across four warm sweeps, frames with nonzero slide
offsets fell from 225 to 21. Native frames matching the pose table rose from
27 to 236. Skipping slides alone reduced the worst interval between observed
icon changes from 721 to 443 ms, while the median longest interval grew from
267 to 357 ms.

With those slides suppressed, replaying positions in the bottom strip
reduced the longest observed interval in a warm sweep from a median of 329
to 291 ms. The median largest jump rose from 5.0 to 12.6 px. The next version
checks that the pointer falls inside the exported native cursor rectangle,
reuses the native Cairo shelf as the width changes, and limits changes at the
handoff between replayed and received positions to three pixels per draw.
All 540 eligible guest frames matched the exported icon position and size
within 0.002 px in Chrome. The exported table grew to 149,760 bytes.

| Chrome, four warm sweeps per mode with hover slides suppressed | Guest frames only | Browser follows pointer between guest frames |
| --- | ---: | ---: |
| Median longest interval between observed icon changes | 285 ms | 293 ms |
| Worst observed interval | 997 ms | 474 ms |
| Median largest icon step | 5.1 px | 6.1 px |
| Median distinct visible icon positions | 73 | 67.5 |

The sampled icon naturally slows down as the pointer moves away. Applying
the same 1.7 px motion threshold to its exact native center at 60 Hz can
produce an interval of about 450 ms during this sweep with no processing
delay. The interval metric reflects both the desired motion and stalls.
Known pointer steps between two distinct native poses measure response
without that ambiguity.

Chrome stepped the pointer between guest x = 300 and x = 340 eight times
per mode and height. Each step started after settling on the previous pose.
The test observed the horizontal transform used to paint the Firefox icon
in each animation frame, with the exported Cairo transform as the target.

| Hover height in the demo | Metric | Guest frames only | Browser follows pointer |
| --- | --- | ---: | ---: |
| 14 px above the bottom | First 1 px of motion, median | 100 ms | 17 ms |
| 14 px above the bottom | Within 1 px of target, median | 233 ms | 106 ms |
| 30 px above the bottom | First 1 px of motion, median | 92 ms | 17 ms |
| 30 px above the bottom | Within 1 px of target, median | 225 ms | 109 ms |

All 32 steps reached their target. The narrower 780 ms measurement windows
counted only already-running hover changes. With the browser following the
pointer, the slowest first movement was 19 ms and the slowest arrival was
156 ms. Comparing these steps with the longer sweeps distinguishes the
improvement in interaction lag from the native icon's stationary intervals.

The exact local Chrome route passed a live hover sweep without the shelf
disappearing. It opened the native Clock calendar, resumed hovering
outside the calendar, verified all eleven pins, handled keyboard exit,
reset the session, and switched to the GIF and back to a fresh guest.
An isolated guest check confirmed that reordering items still starts the
native slide. [Open the Chrome trial](http://127.0.0.1:8100/?variant=vectorcoalesced&direct=1&painttrace=1&smp=1&geometrycache=1&spriteMotion=adaptive&guestIcons=1&svgMotion=auto&previewFix=1&reservationFix=1&tooltipPosition=1&modelFrame=1&popupArea=1&trayTrial=1&gilTrial=1&poseMotion=1&hoverSlide=1#try-docking)

### Smoothing the return to pointer tracking and pacing the draws

The draw trace found four icon jumps of 5–11 px when a matching guest
pose arrived after a frame that could only be painted from guest positions.
The browser had discarded its previous position at that boundary. The fix
tracks the last displayed coordinates while it has separate icon layers, so
the next matching pose can start from what was actually visible. Pointer
tracking still requires a matching native pose and stops during clicks.

| Chrome, four warm sweeps per setting | Reset position at handoff | Keep displayed position |
| --- | ---: | ---: |
| Draw-to-draw center jumps greater than 3 px | 4 | 0 |
| Largest draw-to-draw center jump | 11.1 px | 2.5 px |
| Median largest step from sampled icon pixels | 8.3 px | 3.8 px |

Guest frames could also redraw the shelf between two browser animation
callbacks. A second comparison kept the handoff fix enabled and let incoming
frames and pointer motion share one paint on each browser refresh. The
first ready frame is still presented immediately.

| Chrome, four warm sweeps per setting | Immediate guest paints | Paint on browser refresh |
| --- | ---: | ---: |
| Draws of the shelf | 846 | 660 |
| Draws less than 8 ms after another draw | 173 | 12 |
| Median largest step from sampled icon pixels | 3.6 px | 3.2 px |
| Median longest interval between observed icon changes | 256 ms | 174 ms |

A wider test moved through 420 pixels of the shelf in each direction. It
sampled the positions and sizes of all eleven painted icons each refresh and
compared them with the exported native target for that sample's pointer
position. Refresh pacing removed intervals with multiple draws. With a fixed
limit of three pixels per draw, it also increased tracking error as the
pointer crossed the whole shelf. The adaptive limit allows three to five
pixels while following consecutive native targets and retains the lower
limit when pointer tracking resumes after a handoff.

| Chrome, two full-width sweeps per mode and height | Fixed motion limit | Adaptive motion limit |
| --- | ---: | ---: |
| P90 largest icon corner error, 14 px above the bottom | 6.3 px | 4.4 px |
| P90 largest icon corner error, 30 px above the bottom | 5.5 px | 5.0 px |
| Largest icon position change sampled between refreshes | 3.0 px | 5.0 px |

There were no intervals with multiple draws in either refresh-paced mode.
The adaptive mode stayed closer to the pointer's native targets during a
sweep while allowing larger movement in an individual refresh. The exact
Chrome route passed the live hover, native Clock calendar, keyboard exit,
reset, and GIF checks. [Open the refresh-paced Chrome trial](http://127.0.0.1:8100/?variant=vectorcoalesced&direct=1&painttrace=1&smp=1&geometrycache=1&spriteMotion=adaptive&guestIcons=1&svgMotion=auto&previewFix=1&reservationFix=1&tooltipPosition=1&modelFrame=1&popupArea=1&trayTrial=1&gilTrial=1&poseMotion=1&hoverSlide=1&poseContinuity=1&posePacing=1&poseRate=1#try-docking)

The native renderer now also avoids starting a slide for hover zoom when
the item order is unchanged. A test sends two cursor positions through
real geometry and Cairo rendering, checks the painted positions, then
reorders two items and verifies that the slide still runs without restarting
on the next hover move. The renderer and visual run passed 787 tests. Its
15 popup screenshot failures were reproduced with the hover change disabled
using the same CI theme and settings backend. The separate Python 3.14 smoke
file, website suite, Ruff, and the CI type check passed.

Firefox can also paint from the native position table using the Canvas
path. In eight steps per setting at each of the two tested heights, median
first movement fell from 100–133 ms to 18–19 ms. Median arrival within one
pixel of the native target grew from 326–359 ms to 343–437 ms. The Firefox
trial rendered matching native poses, opened the Clock calendar, kept hover
working outside the calendar, and returned to the GIF. The later arrival
needs separate measurement before choosing the path for Firefox.

In the slowest Firefox steps, pointer tracking stayed active for all six
draws. Several successive draws were 80–120 ms apart. Caching the Cairo
backdrop as pixels reduced its median draw time slightly. Across eight
warm steps per height and mode, the median total paint remained about
1.1–1.3 ms, while the median time between paints remained 80–91 ms. Median
arrival fell from 400 to 366 ms at the lower height and increased from 351
to 421 ms at the higher height. Rasterizing the backdrop did not resolve
the delay between callbacks.

Running Firefox in a graphical X11 window reproduced the delay. During
browser-controlled hover, the median draw interval was 86 ms at both
heights, with median paint work of 1.6–1.7 ms. First motion took about 18 ms
and arrival took 398–457 ms. The same graphical run passed the Clock and
GIF checks. The later arrival also occurred with a graphical window and
the native pointer positions continuously available.

### Browser-timed icon animation in Firefox

Firefox can animate Docking's exported transforms on its existing SVG icon
layer. It starts from the current visible transform and keeps the native
X11 popup mask. The browser carries out the transition without one Canvas
draw per position. In a paired graphical run, measurement of the animated
transform reached one pixel of Docking's target after 105–122 ms at the two
tested heights. The Canvas path took 221–363 ms in the same run.

Independent pixel captures from the Firefox window also showed a gain.
These measure the orange icon's visible center against its final position
in each step, rather than reading the transform from the browser.

| Firefox, eight warm steps per mode and height | Canvas | SVG animation |
| --- | ---: | ---: |
| Median visible arrival, 14 px above the bottom | 498 ms | 264 ms |
| Median visible arrival, 30 px above the bottom | 315 ms | 180 ms |

All 1,943 screen captures in that run contained the icon. A separate test
verified that an overlapping native GTK window obscures the SVG icons and
that they reappear after it closes. The Clock calendar and GIF switch also
worked. In a 180 ms deliberate page stall, the icon pixels changed once
in 13 of 32 stalls and remained still in the others. This SVG path can
shorten the transition while the page is responsive. It does not establish
compositor-independent motion through sustained page stalls.

The normal local site now serves the verified Chrome and Firefox paths
when its matching motion sidecars are bundled and shared memory is
available. Its guest capture command reproduces the sidecars from the
pinned R11 image. The cleaned snapshot was 50 MiB compressed and exported
the exact same position table as the measured trial. The ordinary desktop
path passed the same live checks with reduced motion selected. Fresh
Chrome and graphical Firefox sessions passed the native Clock and GIF
checks from the normal site. [Open the standard local preview](http://127.0.0.1:8110/#try-docking)

### Time to open the native calendar

In the standard Chrome preview, the first Clock click showed the calendar
after 1,107 ms. Across 11 subsequent clicks, the median was 822 ms with a
664–982 ms range. These times start at the browser's button release and end
when the calendar appears in the VNC canvas. Closing the calendar took a
median of 343 ms in the same run.

With guest timing enabled, 11 warm opens took a median of 888 ms. The button
release took 224 ms to reach the GTK handler. The X server received it in
45 ms, and GTK picked it up 178 ms after the server timestamp. All stage
figures are independent medians. The handler took 121 ms, and GTK reached
its first calendar draw signal 277 ms after entering the handler. From that
draw signal to visible pixels took 383 ms. The popup's work area and position
lookup accounted for just 2–3 ms of handler time.

Five warm opens with an independent X11 pixel sampler also found a delay
inside the guest. The first X11 reads that contained calendar pixels began
289–335 ms after GTK's draw signal. Each read took 15–134 ms. Chrome painted
the matching VNC rectangles 4–12 ms after receiving them. The sampling
interval and read durations limit how precisely these runs can locate the
first visible X11 frame.

Docking now keeps the GTK calendar and its frame for subsequent opens and
resets the selection to the current date. Eight interleaved warm opens per
setting in the same Chrome guest gave the following medians.

| Time | Rebuild on open | Reuse on open |
| --- | ---: | ---: |
| GTK release handler | 112 ms | 47 ms |
| Calendar preparation and show | 101 ms | 36 ms |
| Browser release to visible calendar | 941 ms | 882 ms |

The standard preview snapshot picks up these two popup functions from the
same source as the desktop app. The saved portion is in the GTK handler.
Frame delivery and input processing in the guest still account for most of
the warm interaction time.

### Tracing the calendar frame inside the guest

Native timing narrowed the delay after the first calendar draw signal. The
following results cover six warm opens of the reused Calendar in Chrome.
GDK submitted the 222×174 popup buffer 102–185 ms after the draw signal.
The first matching copy to the X11 root framebuffer started another
122–275 ms later. The copy itself took 0.7–2.4 ms. The first matching RFB
rectangle reached the browser 79–128 ms after the copy started. Visible
pixels followed rectangle processing by 3–18 ms.

In each warm open, a compositor round trip started between GDK's submission
and browser presentation and took around 82 ms or more. The time includes
X server work and scheduling. The earlier comparison of `XFlush` and
`XSync` removed the compositor wait and still showed similar pauses during
pointer sweeps, so the round-trip duration alone does not predict the gain
from changing it.

### Raising the VNC update cap once the browser draws the shelf

TigerVNC uses its configured frame-rate limit to schedule the check for
pending screen updates. In the accelerated preview the browser draws shelf
motion, and VNC carries the real desktop and GTK popups. The first separate
90 Hz run had overlapping popup delivery times, so the next comparison
alternated 30 and 90 Hz in the same Chrome guest.
[TigerVNC's update timer](https://github.com/TigerVNC/tigervnc/blob/v1.15.0/common/rfb/VNCServerST.cxx#L568-L616)

| Median across eight warm calendar opens per setting | 30 Hz cap | 90 Hz cap |
| --- | ---: | ---: |
| Browser button release to visible calendar | 837 ms | 687 ms |
| GDK frame submitted to X11 framebuffer copy | 184 ms | 183 ms |
| X11 framebuffer copy to matching RFB rectangle | 95 ms | 57 ms |
| RFB rectangle processing to visible calendar | 9 ms | 10 ms |

Matching RFB rectangles arrived 63–153 ms after the guest copy with the
30 Hz cap and 41–77 ms after the copy with the 90 Hz cap. The shorter
delivery is specific to the VNC stage. The total click time also includes
variable input and GTK work. The accelerated snapshot now captures the
90 Hz setting.

Four continuous Chrome pointer sweeps per setting checked the shelf's
browser-drawn icon positions. The median sweep took about 4.9 seconds at
both rates and drew 252 and 249 distinct positions at the 30 and 90 Hz caps
respectively. The 90th percentile gap between position changes was 28 ms in
both settings. The median longest gap per sweep was 52 ms at 30 Hz and
47 ms at 90 Hz, with the largest single gap reaching 56 ms at 90 Hz.

A fresh Chrome run used the normal local site and read back the 90 Hz cap
from the rebuilt snapshot. Its six warm calendar opens took 655–934 ms,
with an 843 ms median. Chrome and graphical Firefox both showed the shelf
hover and the native calendar, then switched back to the GIF. Chrome also
passed the keyboard and reset checks.

### Reducing overlap queries and X11 painting during popup opens

Eight warm opens per setting in the 90 Hz Chrome guest compared synchronous
compositor submission with asynchronous submission. With `XFlush`, the
first compositor copy request after GDK's submission came in 4 ms at the
median, down from 143 ms with `XSync`. The matching framebuffer copy still
started 156–175 ms after GDK's submission at the median. Browser-visible
opens took 831–832 ms. Moving the wait out of the compositor left queued
work in the X server.

The GTK-side tracker also queried the window stack each time the Calendar
mapped. It now sends the dock geometry request with the root tree request
and queues the candidate window queries before reading the dock geometry.
It resolves the actual root child when a window manager reparents the dock.
A native X11 check covered overlapping and hidden windows, reparenting, and
cleanup when the dock was destroyed.

| Chrome, eight warm opens per mode and run order | Serial queries | Pipelined queries |
| --- | ---: | ---: |
| Median handler return to GTK draw, serial first | 193 ms | 172 ms |
| Median handler return to GTK draw, pipeline first | 178 ms | 164 ms |
| Median button release to visible calendar, serial first | 751 ms | 789 ms |
| Median button release to visible calendar, pipeline first | 759 ms | 724 ms |

Image-backed GTK painting also moved work out of the X server. In separate
Chrome guest runs with eight measured opens each, median time from GTK's
draw signal to frame submission rose from 99 to 142 ms, while median
submission to X11 framebuffer copy fell from 156 to 72 ms. Traced Pixman
calls in the X server used a median of 55 ms of thread CPU in that latter
interval on the standard surface and 23 ms on the image-backed surface.
The median visible open was 832 ms with standard surfaces and 737 ms with
image-backed surfaces. The accelerated snapshot applies the image mode to
Docking's GTK process. [GTK 3 backing surfaces](https://github.com/GNOME/gtk/blob/3.24.49/gdk/gdkwindow.c#L9534-L9576)

The rebuilt standard site measured a 695 ms median across eight warm
Calendar opens in Chrome, with a 544–878 ms range. The previous standard
snapshot measured 843 ms in a separate session. Four continuous Chrome
sweeps gave a 28 ms median 90th-percentile gap between distinctly painted
positions and a 59 ms maximum gap. The pose tables matched byte for byte.

Chrome and graphical Firefox passed the live hover, native Calendar, and
GIF checks, and Chrome passed the keyboard and reset checks. A second GTK
window hid the part of the shelf it covered and the shelf reappeared when
that window moved. The independent overlap and Firefox checks passed when
run separately after initial timeouts or early assertions in a concurrent
browser run.

### Tracing button release through GDK

The trace matched each left-button release by its X11 event timestamp
across the X server, the GDK X11 event reader, GTK dispatch, and Docking's
callback. Across eight warm opens in Chrome, the server wrote the event
about 13 ms after its timestamp at the median. GDK read it another 49 ms
later and took 75 ms to dispatch it. Docking's callback started 1.5 ms
after dispatch began. These are independent medians.

The interval inside GDK includes pointer reconciliation when its implicit
button grab ends. GDK queried the root, the window manager's frame around
the dock, and Docking's window on every measured release. The probe batched
queries for the preceding window chain and consumed their fresh replies
when the requested XIDs matched. A native X11 check verified matching
positions, button and modifier state, moved pointers, and destroyed
windows. [GDK pointer reconciliation](https://github.com/GNOME/gtk/blob/3.24.49/gdk/gdkdisplay.c#L1005-L1032)

| Chrome, eight warm opens per mode and run order | Serial queries | Batched queries |
| --- | ---: | ---: |
| Median GDK read to dispatch, serial first | 101 ms | 56 ms |
| Median GDK read to dispatch, batch first | 129 ms | 72 ms |
| Median release to visible Calendar, serial first | 691 ms | 712 ms |
| Median release to visible Calendar, batch first | 810 ms | 756 ms |

Both predicted replies were used on every batched open. The first query
and the final GDK error-trap synchronization still account for most of the
wait. In one run the serial child queries often completed in under a
millisecond each. The synchronization after releasing the server grab
took 65–114 ms in four opens. Batching the pointer queries remains a
private experiment because time to visible pixels varied in both
directions. [GDK error-trap synchronization](https://github.com/GNOME/gtk/blob/3.24.49/gdk/x11/gdkdisplay-x11.c#L2674-L2693)

### Skipping the error-trap wait after releasing the X server grab

GDK flushes `UngrabServer` after its pointer queries and then checks its X11
error trap. The checked requests already have replies. When
`UngrabServer` is the sole outstanding request, the trap can return without
another server round trip because that request has no protocol errors.
[X11 UngrabServer](https://xorg.freedesktop.org/archive/X11R7.7/doc/xproto/x11protocol.html#requests:UngrabServer)

| Chrome, eight warm opens per mode and run order | Standard trap | Guarded trap |
| --- | ---: | ---: |
| Median time in synchronization, standard first | 22.2 ms | < 0.1 ms |
| Median time in synchronization, guarded first | 0.3 ms | < 0.1 ms |
| Median release to visible Calendar, standard first | 760 ms | 684 ms |
| Median release to visible Calendar, guarded first | 943 ms | 818 ms |

The guard applied to all 16 measured opens. In the second run, the standard
trap was already quick and other stages contributed to the difference in
total click time. The r12 guest loads this helper only for the accelerated
Docking process and only builds it for the verified ARM64 GDK binary. It
checks the error trap call site and X11 request sequence before skipping
the wait.

The release build passed the Chrome and graphical Firefox live tests.
Chrome also confirmed that the helper was loaded, opened and dismissed the
native Clock menu, reordered a pin by dragging it, and opened the next menu
after the drag ended. The reduced-motion guest passed its desktop and reset
checks. The two release builds exported identical shelf position tables.

Separate release-build timing sessions still varied. With eight warm opens
per run, r11 measured a 731 ms median (576–827 ms). The rebuilt r12 measured
813 ms (671–1,017 ms) in its first run and 666 ms (489–1,147 ms) in the
repeat. These whole-pipeline numbers do not establish a consistent
release-to-pixels improvement across independent browser sessions.

### GTK 3 Broadway as a display path

Broadway is GTK 3's browser display backend. The experiment ran the pinned
Docking package and an ARM64 Broadway daemon inside the same two-CPU
Unkernel guest as the standard preview. The page used the Broadway canvas
client and connected directly to the guest's daemon over its virtual
network channel. The host served static files. [GTK 3 Broadway backend](https://docs.gtk.org/gtk3/broadway.html)

| Eight warm Calendar opens | Median | Range |
| --- | ---: | ---: |
| Chrome, native host Broadway control | 23 ms | 16–47 ms |
| Chrome, Unkernel Broadway guest | 520 ms | 430–601 ms |
| Firefox ESR, Unkernel Broadway guest | 469 ms | 397–554 ms |

These runs measured from button release to visible native Calendar
pixels. The Broadway harness used browser input events and read Broadway's
canvas. The earlier r12 measurements used RFB input and pixels. Both
Broadway runs displayed the full GTK applet.

In Chrome, four continuous pointer sweeps of about four seconds each
produced 18–20 distinct shelf frames. The 90th-percentile gap between
frames was 208–250 ms. The standard shelf's browser renderer measured about
28 ms in the earlier sweeps. Broadway displayed and dismissed the Clock
context menu. In a drag test the pinned order stayed the same. The
reduced desktop service used for the Broadway experiment does not track
or activate other applications' windows.

A native control confirmed that a GTK 3 process can keep its X11 default
display, open a second Broadway display, and map a GTK Calendar window
onto that second display.

### Sending the Calendar alone through Broadway

The hybrid guest keeps the normal X11 desktop, VNC input, and browser shelf.
One Docking process opens the real Clock Calendar on either X11 or a second
Broadway display. The browser clips the transparent Broadway iframe to the
native Calendar rectangle, so input outside it reaches the X11 desktop.
The exported shelf position table matched the r12 release byte for byte.

Each Chrome session ran two five-cycle blocks on each display. The table
excludes the first cycle of each block. Both displays used the same RFB
button-release timestamps. The X11 detector sampled the desktop canvas.
The Broadway detector waited for a painted Calendar surface to be visible
at its final popup position.

| Median across eight warm cycles per display, in each run | X11 open | Broadway open | X11 close | Broadway close |
| --- | ---: | ---: | ---: | ---: |
| X11 first | 731 ms | 456 ms | 288 ms | 369 ms |
| Broadway first | 652 ms | 517 ms | 295 ms | 397 ms |

Chrome clicked the Calendar's month arrow in the overlay, saw the native
month change, and clicked the Clock on the X11 shelf again to close it.
The first Broadway open took 2.1–2.5 seconds in these runs and included
opening the second GDK display. Subsequent opens were 135–275 ms faster
at the median. Subsequent closes were 81–102 ms slower. These figures
cover the Clock Calendar only.

The separate local trial passed Calendar interaction and the GIF toggle in
Chrome and graphical Firefox ESR. Chrome also verified that Shift+Escape
returns focus to Reset after interacting with the overlay and that Reset
starts a fresh guest. [Local Calendar trial](http://127.0.0.1:8186/#try-docking)

### Easing the Chromium shelf as the pointer stops

Chromium's Canvas renderer limited travel toward a new pose to a nearly
constant number of pixels per refresh. Once the pointer stopped over a
target, the last several refreshes could still take equal steps before
stopping abruptly. The renderer now reduces each step as the icons approach
a stationary target and finishes exactly once within one pixel.

Two Chrome sessions, with opposite run orders, measured eight abrupt
pointer movements per setting at each of two heights. Across the four
session-and-height medians, the largest icon position or size change on the
last moving frame fell from 1.03–1.43 px to 0.13–0.32 px. Median time to reach
within one pixel of the target fell from 76–89 ms to 69–85 ms. The largest
observed change on any frame rose from 2.38 px to 2.73 px. The standard
website now uses this easing on its Chromium Canvas path.

### Firefox animation under page stalls

The existing SVG animations use linear Web Animations timing. An ease-out
curve alone could not resolve sparsely presented frames in a graphical
Firefox ESR session. Mid-transition observations frequently arrived
100–300 ms apart. CSS easing can alter the progression between presents
when the browser produces those frames. [Web Animations timing](https://www.w3.org/TR/web-animations-1/#time-transformations)

A second test compared the same Docking positions and icon images on the
existing SVG layer and on independently transformed HTML images. An X11
pixel sampler read the Firefox icon's visible center from the browser
window. Normal hover steps reached one pixel of the final center in a
median 289 ms for SVG and 292 ms for HTML, with eight steps per mode.
With a 155 ms JavaScript stall started just after the animation began,
pixels moved while blocked in three of eight SVG trials and four of eight
HTML trials. Both usually presented only the final position after the
stall. HTML images did not offer a repeatable improvement in this test.

### Flushing the Calendar hide command

GTK sends Broadway hides through its queued display output. The experiment
flushed the secondary display immediately after the real Calendar window
completed its hide call. Browser and guest timestamps were aligned with
less than a millisecond of uncertainty. [GDK display flush](https://docs.gtk.org/gdk3/method.Display.flush.html)

| Median across eight warm closes per mode, in each run | Queued | Immediate flush |
| --- | ---: | ---: |
| GTK hide to Broadway command, queued first | 179 ms | 2.2 ms |
| GTK hide to Broadway command, flush first | 157 ms | 1.5 ms |
| Button release to hidden Calendar, queued first | 390 ms | 186 ms |
| Button release to hidden Calendar, flush first | 310 ms | 231 ms |

The hide call took 3–4 ms in either mode and the explicit flush added
0.8 ms. At least 163 ms of median release-to-hide time still passed before
the GTK hide began. Chrome also confirmed that the month arrow changed the
real Calendar before the dock closed it again.

### Preparing the first Calendar before capture

The trial now opens the secondary GDK display and realizes the actual GTK
Calendar while building the snapshot. It leaves the window hidden, restores
it on the same Broadway display, and positions it on the first Clock click.
The saved shelf position table matches the standard r12 table byte for byte.

Three fresh Chrome restores for each setting used immediate display flush
in both modes. The median time from button release to the first painted
Calendar fell from 2,637 ms (2,463–2,752 ms) to 502 ms (411–879 ms).
Median website readiness, including Browser and GTK display connection,
was 6.6 seconds with on-click setup and 6.4 seconds with capture-time
setup. The prepared snapshot added about 0.45 MiB compared with the
instrumented unprepared snapshot. The updated separate local trial passed
Calendar interaction and GIF switching in Chrome and graphical Firefox.
Chrome also passed focus exit and Reset. [Local Calendar trial](http://127.0.0.1:8186/#try-docking)

### Drawing only the browser shelf strip

The browser previously cleared and redrew a transparent canvas the size of
the guest desktop. Docking's paint stream sends a 125-pixel-tall shelf for
the starter layout. The same drawing in a 960×125 canvas uses 77% fewer
backing pixels than the 960×540 canvas. The canvas is aligned to the
bottom of the desktop. Firefox keeps its SVG icon animation in desktop
coordinates, and the canvas clips native windows at their translated
positions.

An independent X11 sampler read the visible Firefox icon's center in two
graphical Firefox ESR sessions. Each setting had eight pointer steps in
each session on the same running guest. The median time to get within one
pixel of the final center fell from 335 to 213 ms with the original canvas
first, and from 260 to 189 ms with the cropped canvas first. These are
isolated pointer steps. The sessions still contained longer frame gaps.

### Stopping redraws after the click animation expires

The native renderer evaluates click and launch effects using monotonic
time. The redraw timer used the number of callbacks to decide when to
stop, so delayed callbacks kept redrawing after the effect had finished.
The timer now follows the latest animation deadline and still queues a
final draw to clear the effect. A shorter request retains a longer
animation's deadline.

In one Chrome session, the same accelerated r12 guest alternated the
callback-count timer with the deadline timer across 12 Clock opens and
closes per mode. Each click waited for its timer to finish. The 350 ms
animation queued 22 redraws per click and ran for a median 1,852 ms under
the old timer. The deadline timer queued three redraws at the median and
stopped after a median 429 ms, including late final callbacks. Median time
to open the Calendar was 650 ms and 658 ms respectively. This change
removes rendering after the effect expires. The first visible Calendar
frame still travels through the native display path.

The regular local preview now uses r13 and the cropped browser canvas.
The r13 network image serves both ordinary and accelerated snapshots.
The r12 and r13 shelf position tables are byte-for-byte identical. Chrome
verified the native Calendar, context menus, pin reordering, window
overlap, keyboard exit, Reset, and the GIF switch. Graphical Firefox
verified hover, the native Calendar, and the GIF switch. The reduced-motion
Chrome run verified the ordinary guest and its Reset and GIF controls.

### Native popup mapping on longitude

The verified r13 checkpoint ran on an Intel i3-7350K with Ubuntu 26.04.1,
Node 24.11.1, Chrome 158.0.8127.88 and Firefox 161. Both browser smoke
tests opened the native Calendar and returned to the GIF. Chrome also
checked the eleven live pins, keyboard exit, and Reset. The ordinary
accelerated preview measured a 578 ms median open (430–791 ms) and a
103 ms median close (62–329 ms) across eight warm Chrome cycles.

Moving the native Calendar before mapping changed its first X11 position
from the old origin to its intended position in a local GTK check. Two
Chrome sessions on longitude compared that ordering and an immediate
GDK display flush on the regular X11 path. Each reported median uses four
opens after omitting the first cycle in each block.

| Warm Calendar open | Current | Position before map | Flush after map | Position and flush |
| --- | ---: | ---: | ---: | ---: |
| Current first | 575 ms | 481 ms | 477 ms | 555 ms |
| Current in the middle | 410 ms | 414 ms | 457 ms | 484 ms |

Guest and browser clocks were aligned within about 1.3 ms at either end.
The map section took 7–19 ms at the median. Time from the first GTK draw to
browser pixels took 216–293 ms and accounted for the largest measured share.
The current ordering and output were retained after this comparison. The
raw results and fixed-anchor probe are in `artifacts/live-checkpoint` and
`artifacts/live-work/popup-position/probe-longitude.mjs` on longitude.

### VNC encoding for native window updates

The accelerated preview draws shelf motion separately and sends native
desktop windows through VNC. On longitude, two Chrome sessions selected
Tight, Raw, or Hextile in turn with the same r13 guest running. Each result
uses four warm Calendar opens per mode after omitting the first cycle of
each block. The browser trace checked the actual rectangle encoding.
Transport bytes include every VNC update from release until the Calendar
became visible.

| Mode | Open time, Tight first | Open time, Hextile first | Transport, Tight first | Transport, Hextile first |
| --- | ---: | ---: | ---: | ---: |
| Tight | 459 ms | 435 ms | 179 KiB | 148 KiB |
| Raw | 367 ms | 405 ms | 1,042 KiB | 1,204 KiB |
| Hextile | 347 ms | 384 ms | 35 KiB | 49 KiB |

The accelerated preview now offers Hextile first for its native window
rectangles. It still offers the other encodings. The ordinary VNC preview,
including reduced-motion sessions, keeps the standard noVNC preference
order. Logs and the same-guest probe are in `artifacts/live-checkpoint`
and `artifacts/live-work/popup-position/encoding-probe.mjs` on longitude.

A fresh Chrome run against the normal preview verified Hextile rectangles
and measured a median warm open of 432 ms (366–640 ms) and close of 65 ms
(54–133 ms), with eight samples each. Chrome verified Calendar, the Clock
context menu, pin dragging, a native window covering the shelf, a real
PCManFM window, Reset, and the GIF switch. The reduced-motion guest still
sent Tight rectangles. Graphical Firefox verified hover, the real
Calendar, and the GIF switch.

### Shelf frame preparation during clicks

Two Chrome sessions alternated the existing shelf-frame assembly with reuse
of decoded icons while the pointer was pressed or the hover animation was
suspended. Only a few of these frames carried separate icons. The guest
already sends complete SVG for active click effects and pin dragging.
Combined frames took 8–11 ms at the median to prepare. Reusing decoded
icons took 8–9 ms at the median for the corresponding frames. Warm Calendar
opens took 432 and 356 ms in the two control runs and 385 and 441 ms with
reuse. The standard preview retains its current frame preparation. The
probe is `artifacts/live-work/browser-paint/shelf-cached-clicks.mjs` on
longitude. Its logs are `shelf-assembled-first.log` and
`shelf-cached-first.log` under `artifacts/live-checkpoint`.

### Redirecting only the X11 shelf

Xvnc normally sends pixels composed by xcompmgr, even after the
accelerated preview has taken over painting the shelf. Removing xcompmgr
or using X11 automatic redirection left a black strip at the bottom in
Chrome. Manually redirecting the top-level X11 dock frame alone restored
the wallpaper and left the browser-drawn shelf and the real GTK Calendar
visible. This experiment used a separate X11 connection for the shelf;
closing that connection returns the window to the server's prior
redirection state.
[X Composite protocol](https://xorg.freedesktop.org/archive/current/doc/compositeproto/compositeproto.txt)

| Chrome warm Calendar timing | Standard compositor | Shelf-only redirection |
| --- | ---: | ---: |
| Open, standard first, five samples per mode | 353 ms | 317 ms |
| Open, shelf first, six samples per mode | 392 ms | 310 ms |
| Close, standard first | 96 ms | 84 ms |
| Close, shelf first | 69 ms | 91 ms |

The guest stayed running while the compositor mode changed. The first
cycle of each block was omitted. A variant that also claimed the
compositor selection had inconsistent open times. The probe is
`artifacts/live-work/browser-paint/compositor-path.mjs`; the checked
Chrome runs and captured pixels are under `artifacts/live-checkpoint`
on longitude.

The separate local preview applies shelf-only redirection before the VNC
canvas is attached. In a fresh Chrome run, eight warm opens took a median
311 ms (268–452 ms), and eight closes took a median 82 ms (51–151 ms).
Chrome passed the native Calendar and menu, pin reorder, overlapping
window, Files, keyboard exit, Reset, GIF, and reduced-motion checks.
The regular compositor and native shelf recovered after a forced
shelf-stream disconnect. Graphical Firefox verified shelf-only mode,
wallpaper to the bottom edge, hover, the real Calendar, and the GIF switch.
The main preview continues to use the full compositor. Transparency
across every applet and window style still needs broader coverage.

### TigerVNC rate and framebuffer comparison after Hextile

A separate r13 capture allowed just the VNC update limit and framebuffer
comparison to be adjusted from X11 for benchmarks. Its pose table matched
the regular capture byte for byte. Chrome read back each setting and
verified Hextile on the Calendar rectangles. The guest stayed running
through each A–B–B–A sequence. Each value is the median of ten warm
samples per setting.

| Setting | Calendar open | Calendar close | Transport until open |
| --- | ---: | ---: | ---: |
| 90 Hz cap | 363 ms | 85 ms | 33 KiB |
| 180 Hz cap | 380 ms | 73 ms | 43 KiB |
| Automatic comparison | 339 ms | 85 ms | 33 KiB |
| Always compare | 360 ms | 101 ms | 21 KiB |

The 90 Hz cap and automatic comparison remain in the regular preview.
The settings capture and probes are in `artifacts/live-work/popup-position`;
the corresponding logs start with `hextile-rate-` and `hextile-compare-`
in `artifacts/live-checkpoint` on longitude.
[TigerVNC settings](https://github.com/TigerVNC/tigervnc/blob/v1.15.0/unix/xserver/hw/vnc/Xvnc.man)

### Sustained hover with and without the full compositor

A 60 Hz X11 pointer traversed a 48-pixel span around the Firefox pin
for each 3.6-second sweep. An independent screenshot sampler tracked
the orange icon's visible center and area at about 60 Hz in graphical
Firefox and Chrome on longitude. The first sweep in each Firefox
session was slower and is reported separately. The table uses the
median per-sweep 90th percentile of the intervals between visible icon
changes. Firefox uses three warm sweeps per browser session. Chrome
uses four sweeps per setting in one run order.

| Browser and run order | Full compositor | Shelf-only redirection |
| --- | ---: | ---: |
| Firefox, full first | 50 ms | 34 ms |
| Firefox, shelf first | 50 ms | 37 ms |
| Chrome, full first | 32 ms | 27 ms |

In Firefox the first-sweep 90th percentile was 67–68 ms with the full
compositor and 50 ms with shelf-only redirection. The two faster
sessions also delivered more pointer events to the page. No icon was
missing from a sampled image in these sweeps. Individual gaps over
100 ms still occurred in Firefox.

The cropped Firefox SVG viewport and the CSS-transition trial both
stayed near 50 ms in warm sweeps with the full compositor. Two paired
runs reused its canvas backdrop when the image, native bounds, and
window coverage stayed the same. This avoided 51–65% of backdrop
draws in the warm reuse sweeps. Its warm 90th-percentile visible gaps
were 50–51 ms, close to the redraw path's 50–52 ms. The regular
website keeps its existing Firefox painter.

### Transparent native popups in the faster trial

The full compositor blended a half-opacity GTK popup against a
wallpaper pixel of RGB `(79, 150, 66)`, producing `(149, 82, 118)`.
The shelf-only compositor produced `(110, 7, 85)` at the same position.
The real Docking folder stack also opened with a black rectangle
around its cards on the faster path. The main preview therefore
continues to composite all native windows. The shelf-only preview
is available for motion and opaque-window experiments.

The independent screen sampler, Firefox and Chrome drivers, and static
trial-site generator are in `artifacts/live-work/browser-paint/coalesced`.
The GTK alpha and actual folder-stack checks are one directory up.
Their raw logs and screenshots are in `artifacts/live-checkpoint` on
longitude.

### Skipping shadow classification in xcompmgr

The demo starts xcompmgr with `-n`. The compositor still queries the
window type and can walk child windows to classify types it uses
only when it paints shadows. An ARM64 test build bypassed those
queries in simple composition and retained the same pixel blending
and copy path. The control build's binary ID matched the clipped
xcompmgr build used for the guest. Chrome verified the running
executable and measured the native Clock menu from right-button
release to the first visible text.

| Warm Chrome Clock menu, eight opens per setting | Current | Skip classification |
| --- | ---: | ---: |
| Current first | 367 ms | 356 ms |
| Skip first | 344 ms | 369 ms |

The medians moved in opposite directions. The preview uses the
existing clipped compositor. The test patch and binaries are in
`artifacts/live-work/browser-paint/compositor-type` on longitude.

### Why hovering still sent the full shelf strip through VNC

I compared immediate tooltip updates with a 140 ms debounce and a
disabled-tooltip diagnostic. Graphical Firefox improved in the debounce
trial, and Chrome's two warm sweeps per setting had similar visible gaps.
Real tooltips still appeared and cancelled on leave. The disabled mode
still sent hundreds of KiB through TigerVNC in each 3.6-second hover sweep.
The r14 guest retains the normal tooltip policy.

The regular compositor repeatedly repainted the full 960×125 strip, sent
as a 960×68 rectangle followed by a 960×57 rectangle. Requesting a one-pixel
GTK redraw produced one-pixel updates and left the large rectangles.
An ARM64 xcompmgr event trace identified Openbox's parent frame around the
Docking window. It reported a full bounding-shape change repeatedly
alongside the real input-only shape changes, even with native tooltips
disabled. The frame-adjust code adds empty decoration bounds on the
undecorated dock. [Openbox frame source](https://sources.debian.org/src/openbox/3.6.1-12/openbox/frame.c)

In two Chrome run orders, skipping that empty bounding union suppressed
the bounding notifications while input shape events continued. With
regular GTK invalidation, median per-sweep VNC traffic fell from
395 to 267 KiB and from 489 to 291 KiB. Combining the Openbox change with
one-pixel GTK invalidation reduced 170–186 KiB per sweep to 1–6 KiB in
the completed same-guest comparison. The two combined sweeps had 20 and
23 one-pixel rectangles and zero full-width shelf rectangles.

The r14 accelerated capture loads a small Openbox helper that skips the
empty union. Once the browser shelf is painting, its normal scheduled
GTK redraws use a one-pixel area to drive the same native draw callback.
X11 still tracks the input shape. The full compositor still renders
translucent windows. The installer keeps full redraws for the native
shelf before the stream connects and after it closes.

### Verification of the regular r14 preview

Chrome ran four warm 3.6-second sweeps per build against the frozen r13
site and the built r14 site. Median native display traffic fell from
573 KiB to 5.2 KiB per sweep. r13 sent 64–84 full-width shelf rectangles
per sweep. r14 sent zero. Those counts include the ordinary native
tooltip on both builds.

Graphical Firefox on longitude independently sampled visible icon
pixels. The median per-sweep 90th-percentile gap fell from 67 to 50 ms
across three warm sweeps per build in r13-first order. Every sampled
image contained the icon. The first sweeps were 74 and 66 ms respectively.
Chrome measured warm r14 Calendar opens at a median 518 ms (387–679 ms)
and closes at 87 ms (53–134 ms) in a separate eight-cycle run.

r14 passed the website tests, both Chrome live modes, native stack and
alpha blending, window overlap, pin reorder, Files, and forced native
shelf recovery. Graphical Firefox verified hover, the real Calendar,
and the GIF switch. The known r13 shelf-only compositor issue is visible
in the archived screenshots. The r14 folder stack blends on the same
wallpaper as the full-compositor r13 control.

Graphical Chrome recorded about 34 ms at the 90th percentile on both
published builds in a separate four-sweep comparison. In independent
Chrome sessions, warm Calendar opens measured 448 ms on r13 and 518 ms
on r14. The open medians varied between sessions.

I also alternated the combined changes inside the same Chrome guest.
Each cell is the median of six warm cycles in the indicated order.

| Calendar measurement | Control first, current | Control first, combined | Combined first, current | Combined first, combined |
| --- | ---: | ---: | ---: | ---: |
| Open | 419 ms | 352 ms | 380 ms | 359 ms |
| Close | 90 ms | 119 ms | 125 ms | 95 ms |

The paired results and reproducible drivers are in the r14 research archive.

### Reusing the painted native Calendar window

The r14 GTK trace matched ten warm Calendar opens against the browser's
RFB release and first visible pixels. Clock alignment round trips were
0.7 ms. These are the medians of each stage across the ten samples.

| Stage | Median |
| --- | ---: |
| Browser release to visible pixels | 428 ms |
| Release to Docking's GTK input handler | 63 ms |
| GTK input handler | 27 ms |
| Popup layout and mapping within the handler | 12 ms |
| Handler return to first GTK draw | 102 ms |
| GTK draw | 134 ms |
| Draw end to GDK after-paint | 2 ms |
| GDK after-paint to browser pixels | 126 ms |

In the retained-window trial, hiding a warm native Calendar moved its
already-painted X11 window outside the desktop. Reopening moved that same
window to the applet's current anchor and raised it. The compositor and
TigerVNC still present the actual GTK window. It does not require a second
native layout and draw. The two Chrome sessions used eight measured warm
cycles per setting with opposite run orders.

| Calendar timing | Ordinary first, ordinary | Ordinary first, retained | Retained first, ordinary | Retained first, retained |
| --- | ---: | ---: | ---: | ---: |
| Open | 383 ms | 104 ms | 376 ms | 143 ms |
| Close | 123 ms | 69 ms | 70 ms | 72 ms |

The r15 accelerated guest retains only a Calendar showing the current
date with no top-level keyboard focus. A different selected date or
a disconnected browser shelf uses the ordinary GTK hide and show
lifecycle. A deliberate month change therefore still resets to the
current date through Docking's existing policy. The r15 source applies
the same helper to the Calendar and Clock applets inside the website guest.

Against the built r15 preview, Chrome measured a median 115 ms warm open
(65–152 ms), and 126 ms warm close (54–179 ms), across ten cycles. The
first open was 603 ms in that session. Graphical Firefox showed the
original Calendar and reopened it twice. Its two sampled reopen times
were 232 and 317 ms, including WebDriver and sampling overhead. Chrome
verified month navigation and date reset, the same native Calendar
window parked outside the screen, and recovery to normal map/unmap
after closing the shelf stream. Both Chrome live modes passed repeat
opens, and the existing native menu, drag, and overlap checks passed.
A Chrome run with the dedicated Calendar pin also verified native month
navigation, current-date reset, and repeated opens.

### Opening native menus and drawing Folder Stack labels

I correlated five r15 Chrome opens for each popup with native GTK release,
map, draw, and after-paint. The browser timer stops at the first
substantial pixel change inside the visible popup region.
The best browser-to-guest clock exchanges took 0.47 and 1.57 ms.

| R15 stage | Clock menu | Dock menu | Folder Stack |
| --- | ---: | ---: | ---: |
| Button release to visible | 406 ms | 525 ms | 401 ms |
| GTK release callback | 261 ms | 382 ms | 72 ms |
| Build menu rows | 27 ms | 160 ms | — |
| Map to first draw | 116 ms | 93 ms | 38 ms |
| First GTK draw | 24 ms | 26 ms | 104 ms |
| GTK after-paint to visible | 32 ms | 27 ms | 143 ms |

The catalog lookup took less than 1 ms in these runs. The dock menu
allocated and attached the GTK rows for the entire Add Applet tree on
every right-click. The trial built those rows only when the Add Applet
item was selected. Folder Stack had already prepared the entry and its
geometry, then created the same Pango layout and drew the label and arrow
again during every Cairo animation frame. The trial reused the rendered
label images while keeping the original shadow, rotation, and hit testing.

| Median | Standard first, standard | Standard first, trial | Trial first, standard | Trial first, trial |
| --- | ---: | ---: | ---: | ---: |
| Dock menu visible | 537 ms | 395 ms | 551 ms | 403 ms |
| Build dock menu rows | 157 ms | 26 ms | 150 ms | 27 ms |
| Folder Stack visible | 472 ms | 388 ms | 435 ms | 421 ms |
| First Folder Stack draw | 113 ms | 31 ms | 82 ms | 30 ms |

Each setting used eight measured cycles in each run order. The trace
identified one click routed to the Clock item menu in each session.
Those two clicks are excluded from the dock-menu medians.

The r16 menu also creates each category's contents on selection, so
opening Add Applet itself builds only the category rows. The r16 Folder
Stack retains up to 128 label images keyed by text, size, and arrow
style. The browser guest has a fixed scale. Restoring the r16 accelerated
snapshot yields the same pose table as r15.

In the paired tests the native GTK popup call itself still took
213–225 ms at the median. Folder Stack continued to spend more than
100 ms after GTK's paint before enough pixels arrived to see the
popup. The trial-first stack run also had one 864 ms open. GTK 3's menu
implementation takes a seat grab on a transfer window and moves it to
the menu after mapping. The trace measures the total GTK popup call.
The time spent in each grab is still unmeasured.
[GTK 3 menu implementation](https://github.com/GNOME/gtk/blob/gtk-3-24/gtk/gtkmenu.c#L1788-L1896)

The card-action test found that both r15 and the initial r16 snapshot had
no default handler for inode/directory. The guest session now registers
its installed PCManFM desktop entry for directories.

Chrome confirmed that the two Add Applet submenus can be navigated
with pointer and keyboard input and that selecting Calendar changes
the real Docking pin list. Both final Chrome modes opened Tour notes
in PCManFM by clicking the Folder Stack card. Both modes also passed
Calendar reopen, hover, Reset and GIF switching, and graphical Firefox
passed real Calendar, menu, stack, hover, and GIF checks. A separate
Chrome session verified Escape, native pin reorder and native window
coverage of the browser-painted shelf.

The installed r15 and final r16 builds were also timed in separate Chrome
guests without native instrumentation. The medians below cover four warm
opens after the first open of each surface.

| Warm release to visible | R15 | R16 |
| --- | ---: | ---: |
| Dock menu | 569 ms | 457 ms |
| Folder Stack | 442 ms | 425 ms |

The first dock-menu opens were 922 and 1,172 ms. The first stack opens
were 615 and 601 ms. The standalone stack run shows a small end-to-end
gain even with the large reduction in draw cost measured in the paired
test.

### Reusing realized native context menu windows

An ARM64 tracing library matched calls inside GTK's native popup to the
right-button release and first visible menu pixels. It recorded two
successful GDK seat grabs and four XI device grabs per popup. In the
initial smoke run the first seat grab took about 8–9 ms at the median
with standard placement. The second took 12–13 ms. The native popup call
took 227–321 ms across the four standard opens.

Using the click event's coordinates with GtkMenu popup-at-rect removed
one pointer query. The normal GTK pointer lookup took about 2–4 ms in
these samples. The trial left both seat grabs and native placement
constraints in effect. The main delay was still between the first
seat grab and placement. [GTK 3 pointer placement](https://github.com/GNOME/gtk/blob/gtk-3-24/gtk/gtkmenu.c#L2265-L2305)

The next trial retained one realized GTK menu between openings. The
ordinary close handler still ran and an idle callback destroyed its
rows after GTK could dispatch the selected action. Each reopen fetched
current items and rebuilt their labels and callbacks. The same guest
alternated fresh and reused windows in both run orders.

| Median, eight opens per setting and order | Fresh first, fresh | Fresh first, reused | Reused first, fresh | Reused first, reused |
| --- | ---: | ---: | ---: | ---: |
| Clock menu release to visible | 506 ms | 454 ms | 481 ms | 471 ms |
| Clock menu GTK popup call | 220 ms | 197 ms | 269 ms | 183 ms |
| Dock menu release to visible | 473 ms | 397 ms | 521 ms | 472 ms |
| Dock menu GTK popup call | 274 ms | 200 ms | 306 ms | 218 ms |

A fresh Clock menu called GDK's window constructor 13 times. A fresh
dock menu called it 15 times. Each warm reuse called it once for GTK's
transfer window. Native XCB reply calls dropped from a median of 96
to 68. The transfer and final menu seat grabs both still succeeded.
The two waits together explain a minority of the remaining popup time.

R17 applies the reusable native window to ordinary right-click menus
inside the website guest. The file-manager folder menu keeps its own
window and directory-monitor lifetime. R17 keeps GTK's pointer-based
placement. The geometry table matches r16 byte for byte.

Both final Chrome modes changed and restored the real Clock preference
across menu reopens. Escape and an outside click both dismissed the popup.
The native Add Applet submenus accepted pointer and keyboard input and
added the Calendar applet to Docking's pin list. Chrome also verified pin
dragging and a successful menu open after the drag. Graphical Firefox
passed repeated Clock menu opens, both dismissals, Calendar reopen,
Folder Stack, hover, and GIF switching. Both Chrome live regressions and
the 18 website tests passed on the staged r17 snapshot.

I also compared the published r16 and r17 builds without native trace
hooks in separate Chrome guests. Each median covers four warm opens
after discarding the first open of that menu.

| Warm release to visible | R16 | R17 |
| --- | ---: | ---: |
| Clock menu | 423 ms | 405 ms |
| Dock menu | 457 ms | 313 ms |

The r17 Clock menu ranged from 336 to 738 ms. The r17 dock menu took
306–352 ms. The paired trial still spent 183–218 ms at the median inside
the full GTK popup call with the reused window. Its first grab-to-placement
interval took 92–121 ms, which is the largest remaining interval measured
inside the GTK call.

### Routing click animations through the small shelf redraw

An r17 diagnostic linked the real Folder Stack's GDK paint signal and
compositor Damage events by the popup's X11 window ID. A second hook
recorded Xvnc's clipped blits and RFB sends. Each completed browser rectangle
recorded its absolute receive offset, so the driver could match it to the
guest send carrying those bytes. The best clock exchanges took less than
2 ms in the original smoke run.

In the three standard smoke opens the first GTK paint preceded the
compositor's matching popup Damage receipt by 86 ms at the median. The
compositor queued a copy about 0.4 ms after receiving Damage. The send
followed the copy request by 58 ms. The matching browser rectangle decoded
9 ms after the send, and the browser reported visible pixels another 2 ms
later. The compositor and Xvnc can perform work concurrently. The trace
treats intervening Pixman blits as candidate framebuffer copies.
[TigerVNC's socket output](https://github.com/TigerVNC/tigervnc/blob/v1.15.0/common/rdr/FdOutStream.cxx#L80-L117)

Removing the outer GTK reveal transition produced median differences of
5 ms faster and 85 ms slower in opposite run orders. Splitting GTK and
Xvnc across the guest's two virtual CPUs produced differences of 61 ms
slower and 3 ms faster. Both experiments used eight opens per setting
and order. The regular preview uses the original reveal and CPU policy.

The same X11 trace showed Damage from the dock frame before the popup
appeared. The browser received 960-pixel-wide shelf rectangles while
Docking was running its click-animation timer. The hover and scheduled
shelf redraws already used a one-pixel invalidation when BrowserPaint owned
the visible shelf. The click-animation callback still invalidated the
entire native drawing area.

| Median, eight opens per setting and order | Full first, full | Full first, small | Small first, full | Small first, small |
| --- | ---: | ---: | ---: | ---: |
| Release to visible stack | 482 ms | 318 ms | 399 ms | 390 ms |
| First GTK paint to visible stack | 166 ms | 123 ms | 151 ms | 120 ms |
| Full-width RFB shelf rectangles per open | 2 | 0 | 2 | 0 |

The revised redraw caused zero full-width shelf rectangles in all 16
trial opens. Some wide X11 Damage events remained. The RFB measurements
show what the browser actually received.

R18 routes the click, zoom, and pointer-leave shelf callbacks through the
existing one-pixel invalidation. BrowserPaint still runs the real Docking
renderer and sends the full browser shelf frame. When its stream closes,
the helper resumes ordinary GTK invalidation. The native Folder Stack and
desktop compositor retain their animations and alpha blending.

Both Chrome modes passed shelf visibility and hover, repeat Calendar
opens, Reset, and GIF switching. Chrome also verified the real folder
card launched PCManFM, native pin drag worked, and loss of the shelf
stream restored ordinary GTK painting and popup behavior. Graphical
Firefox passed hover, native menu and stack opens and dismissal, the
Calendar and GIF switching. The 18 website tests passed.

On the published builds, Chrome's median across four warm Folder Stack
opens fell from 448 ms in r17 (362–671 ms) to 307 ms in r18 (300–477 ms).
R17 sent ten full-width shelf rectangles during those opens. R18 sent
zero. The first opens were 691 and 751 ms in this run. The paired
diagnostic still spent about 120 ms from first GTK paint to visible
stack with the smaller invalidation.

### Pin reordering during native drag

The Chrome probe drags the Firefox pin through the native dock in 36
steps at 33 ms intervals, holds it for 330 ms, and releases. It reads
the actual pin order from Docking's D-Bus service and checks the saved
JSON after each gesture. The trace matches browser RFB pointer messages
to guest reorder callbacks and distinct shelf frames painted before
release. The isolated settings used the same r18 guest.

| Median, two gestures per setting | r18 | Defer save | Defer save and service GTK draws |
| --- | ---: | ---: | ---: |
| Time in config saves during the gesture | 190–262 ms | 0.2 ms | 0.2 ms |
| Drag motion callback p90 | 87–129 ms | 49 ms | 57 ms |
| Release to GTK drag-end completion | 267–519 ms | 224 ms | 122 ms |
| Distinct drag shelf frames painted before release | 1 | 0 | 9.5 |

The baseline range covers the two runs. The deferral-only result comes
from the first run, and the GTK draw result comes from the follow-up. The
final drag-end saves in the follow-up took 33–34 ms with both changes.
All measured gestures persisted the final order.

R19 uses the existing memory-only config scope around the live model
reorder. The original GTK drag-end handler persists the final order. The
accelerated mode requests the small shelf draw while the browser owns
the shelf, then services the queued GDK window update after a slot
crossing. The callback checks that a native drag is still active and
the browser still owns the mapped shelf. This keeps the real GTK grab,
drag image, reorder model, and renderer.

A second comparison balanced both drag directions and used four gestures
per setting. The median number of frames painted before release rose
from zero to seven (six to eight). The median total time in config saves
during the gesture fell from 220 ms to 0.2 ms. Release-to-drag-end
completion rose from 259 ms to 365 ms in that run, so the earlier
improvement in release timing did not repeat. The median
pointer-to-visible time for the available matched trial frames was
493 ms, compared with 321 ms in the first draw trial. The first trial's
median receipt-to-paint time was 19 ms, and the repeat's was 21 ms.

The X server stamps the motion event with a 32-bit monotonic time in
milliseconds. GTK's managed X11 drag forwards the original event time
to the destination callback. Comparing the stamp with the browser
send and the guest's callback clock puts most of the delay after the
X server created the event. In the first draw trial the median browser
send to server timestamp was about 2 ms, and the median from X event
timestamp to Docking's drag callback was about 218 ms. Next measure
X11 event delivery, GDK dispatch, and the time GDK spends finding the
drag target. GDK queues XDND messages within the process for local
targets.
[X server pointer timestamp](https://github.com/XQuartz/xorg-server/blob/master/dix/getevents.c#L1502-L1507)
[GTK 3 X11 drag event dispatch](https://github.com/GNOME/gtk/blob/gtk-3-24/gdk/x11/gdkdnd-x11.c#L2725-L2757)

Both Chrome modes verified the pin list changes in memory while the
button is held and the saved JSON changes on release. Graphical
Firefox verified the actual reordered neighbors on screen. Chrome and
Firefox also passed the Calendar, native menu, Folder Stack, and GIF
checks. Chrome verified Folder Stack's PCManFM action and recovery
from closing the shelf stream. All 18 website tests passed.

### Coalescing pointer input during a native drag

A probe matched 36 XInput motion events to the corresponding
`drag-motion` callbacks during four real pin drags. The median time
from the X server's event timestamp to the XInput read in Docking's
process was 279 ms (82–908 ms). The median from that read to Docking's
callback was 44 ms. Once GDK called the GTK event handler, it took a
median of 0.6 ms to reach Docking's callback.

The native probe recorded 231 synchronous Xlib reply waits during the
four drags. The waits took 1.16 seconds in aggregate, with a longest
individual wait of 84 ms. The matches included GDK reading window
properties, hit shapes, geometry, and translated coordinates. Those
calls ran alongside frame publication, model notifications, and the
rest of the native event loop. The timing identifies the event backlog
and bounds part of its cost. It does not attribute all of the time
before XInput read to any single call.
[GDK X11 event source](https://github.com/GNOME/gtk/blob/gtk-3-24/gdk/x11/gdkeventsource.c#L293-L345)

The pacing trial kept the real GTK X11 drag, movement path, and
button-release handling. It sent the latest pointer position every
72 ms during a held native drag. The report matches the browser move
before noVNC coalescing to the real rendered frame, so it includes the
time the browser spends holding the latest move.

| Median, four equally balanced gestures per setting | Original | 72 ms pacing |
| --- | ---: | ---: |
| Browser move events while held | 36 | 36 |
| Identical-path moves sent over RFB | 36 | 17 |
| Browser move to RFB send | 0 ms | 11 ms |
| Native GTK drag callback latency from RFB send | 580 ms | 188 ms |
| Native shelf frames painted before release | 6 | 8 |
| Browser move to native shelf pixels | 692 ms | 328 ms |
| Release to GTK drag-end completion | 510 ms | 179 ms |

In the earlier run the 72 ms trial moved the median browser-to-visible
delay from 567 ms to 293 ms. The separate 50 ms trial, tested twice,
gave 614 ms. The native order and saved file were correct for every
gesture in both runs.

R20 applies the pacing only when the left pointer press is inside the
current native input rectangle sent by Docking and outside popup
coverage. The normal noVNC button-event flush preserves the final
position before release. GTK still owns the drag image, drop result,
and model. Desktop gestures outside the shelf and the reduced-motion
preview use the normal noVNC movement cadence.

The packaged builds also ran this gesture once in each direction in
Chrome. With the original browser input r19 sent 38 RFB pointer
messages in each gesture, including button events. R20 sent 19 and
18. Both releases persisted the real D-Bus pin order. The production
check caught a focus transition when noVNC focused the canvas after
the first press. The pacing flag now clears on window blur, pointer
cancel, release, or shelf teardown.

All 18 website tests passed. Both Chrome modes passed real held
reorder, final persistence, Calendar, reset, and GIF switching.
Graphical Firefox verified that the live shelf press enabled pacing,
release cleared it, and the moving pin reached the correct order.
Native Clock menus, Folder Stack and its PCManFM action, and recovery
after closing the shelf stream were also verified.

Matching native events in the paired pacing run puts the reduction in
the queue before Docking reads XInput. Per-gesture median X event age at
read fell from 516 to 84 ms. Time from the read to Docking's callback
was 40 ms in both settings. The report matched 30 baseline events and
21 paced events across four gestures each.

### GDK drag target lookup

Two short follow-up sessions sampled the Xlib reply caller address.
The largest caller was the last reply in GDK's child-window geometry
batch, at return offset `0x8bb08` in the pinned GDK binary (build ID
`218b3d4c9961293135bad96956a23f77f2d035a6`). It blocked for a total of
582 ms across 19 replies in the first run and 548 ms across 20 in the
second. The earlier `QueryTree` reply in the same lookup was at offset
`0x8b914`. Those runs used the r19 input cadence and each used two pin
drags. GTK performs the lookup while finding the native drop target.
The research archive includes the binary disassembly and the caller
spans for comparison with the r20 cadence.
[GDK child-window query](https://raw.githubusercontent.com/GNOME/gtk/gtk-3-24/gdk/x11/gdkasync.c#:~:text=_gdk_x11_get_window_child_info)

The same sessions tried sending cached icon operations during the GTK
drag. The median guest paint took 83 ms with the standard path and
36 ms with cached icons in the first session. In reverse order it
took 68 ms with cached icons and 64 ms with the standard path. Both
sessions reordered and persisted the native pin. The rendering change
has mixed evidence and remains a diagnostic trial.

### Openbox frame children during a pin drag

The running Openbox session placed Docking underneath a frame with 56
direct children. The actual dock and a backing window were the two
viewable children. A disposable guest temporarily grouped unmapped
decorations beneath one existing Openbox-owned unmapped child, leaving
three direct children. Both layouts kept the same viewable children and
their stacking order. The browser drove four real warm pin drags per
setting, balanced by direction and test order.

| Median | Standard | Grouped decorations |
| --- | ---: | ---: |
| Time per final GDK geometry batch reply | 13.3 ms | 3.4 ms |
| Time in those replies per gesture | 88.7 ms | 32.7 ms |
| Visible shelf response when standard ran first | 611 ms | 580 ms |
| Visible shelf response when grouping ran first | 515 ms | 583 ms |

A second trial combined grouping with 50 ms browser movement pacing.
Its matched shelf timing was 579 ms compared with 647 ms when the control
went first, and 568 ms compared with 535 ms in reverse order. There
was only one matching baseline gesture in the first comparison. Each
trial used the same application and compositor and verified the real
pin order and saved file after release. The visible results were
mixed, so the Openbox topology and the 72 ms pacing stay as in r20.
[Openbox frame construction](https://github.com/danakj/openbox/blob/master/openbox/frame.c#L78-L145)

### Native drag-end and cancellation

The off-dock browser test reproduced a pinned-guest error. The r20
dock removed the Firefox pin when Escape cancelled the native drag
above the shelf. The pinned package ignored GTK's drag result and
inferred removal from position and the earlier leave signal.

R21 takes the drag-failed result from GTK using the upstream Docking
fix in `013d1fc8`. Drag-off removal requires `Gtk.DragResult.NO_TARGET`.
The drag-end handler now queries pointer coordinates and window
geometry only when GTK reports no target. This also skips the
queries after successful reorders and Escape cancellation.

A paired Chrome trace forced the earlier position-query branch after a
committed drop and compared it with the r21 branch in the same guest.
Both directions and test orders were represented. The old branch made
four synchronous replies after each valid drop. The calls read the
pointer, window property, window dimensions, and translated coordinates.
R21 made none of those replies.

| Median, four committed drags per setting | Earlier branch | R21 |
| --- | ---: | ---: |
| X11 replies inside the drag-end callback | 4 | 0 |
| Time inside those replies | 3.7 ms | 0 ms |
| Total drag-end callback | 90 ms | 66 ms |

Time from browser release to completion remained variable. The
packaged r21 passed Escape cancellation and successful pin persistence
in both Chrome modes. A native gesture deliberately released a pin
off the dock and confirmed removal on disk. A separate native GTK
window supplied a `text/uri-list` drag to an insertion gap and Docking
saved the new file pin. Graphical Firefox passed the shelf, Calendar,
Folder Stack, menu, pacing, and real reorder checks. All 18 website
tests passed.

### Updating the shelf’s overlap from X11 move events

The shelf's GTK-main-thread overlap watcher spent 244 and 389 ms
refreshing the window stack during two r20 drags. The trace recorded
a single root-tree reply taking 211 ms during the second drag. The
watcher rereads the root stack and covering window properties on
every configuration event, including movement of the native drag image.

A diagnostic variant updates rectangles directly from real
`ConfigureNotify` events when the root-window order and the dock
frame match the last snapshot. New windows, visibility changes,
restacking and changes to the dock frame still trigger a full read.
The X11 test exercised native moves into and out of the overlap area,
restacking, dock moves, and map and unmap. It verified the resulting
rectangles and counts of full refreshes.
[X server ConfigureNotify generation](https://github.com/XQuartz/xorg-server/blob/master/dix/window.c#L2152-L2160)

Across four real pin drags in each setting, median full refreshes
fell from six to three and time in full refreshes fell from 250 to
104 ms per gesture. The first order's median pointer-to-visible
timing fell from 644 to 468 ms. In reverse order the standard
median was 668 ms and the variant had one matched gesture at
644 ms. The variant also presented fewer frames in that order.
That first trial prompted a repeat with production overlap checks.

R22 drains batches of real configure events for known windows and
applies their new geometry to the cached root stack. An event from
before the stack read or last accepted geometry update is stale.
A synthetic event or a change to map state, stacking, or dock
position still triggers a full read.

Eight Chrome drags per setting, balanced by drag direction and run
order in the same instrumented guest, confirmed the reduction.

| Median per gesture | Full reads on configure | Update cached rectangles |
| --- | ---: | ---: |
| Full geometry refreshes | 9 | 3 |
| Time inside full refreshes | 234 ms | 114 ms |
| Time inside overlap callbacks | 242 ms | 139 ms |
| Browser input to visible shelf, standard-first run | 382 ms | 295 ms |
| Browser input to visible shelf, incremental-first run | 439 ms | 580 ms |

The browser timing improved in one order and regressed in the other.
The measured reduction is in GTK overlap work. The main delay in
the slower run accumulated before GDK read the native pointer event.

Chrome and graphical Firefox matched screenshots for a real X11
window moving across both ends of the shelf, passing behind and
above it, hiding, returning and moving clear. Both Chrome modes
passed GTK pin reorder and Escape. Chrome also checked drag-off
removal, pinning a real X11 file drop, and opening Tour notes from
Folder Stack. Graphical Firefox passed native Clock menu, Calendar,
Folder Stack, GTK reorder and GIF switch. All 18 website tests passed.

The accelerated Chrome sweep moved the same opaque native window 16
times across both ends of the shelf in each run. Two runs per build
in reverse order sampled both canvases at two fixed shelf points.
R21 showed a disagreement between the coverage mask and the VNC
pixels on 32 intervals. R22 showed 15. The longest interval was
67 ms in both builds. These are sample spans from separate canvases.
The earlier screenshot checks measured the settled composited result.
Coordinating coverage transitions with the framebuffer is still open.

### Carrying shelf coverage with the composed desktop

In the r22 sweeps, either the VNC pixels or the coverage mask could
arrive first. The two runs with r22 had a zero median offset and
disagreements in both directions. Delaying one stream by a fixed
interval would leave some of the mismatches.

Chrome first checked an isolated noVNC receiver with a fragmented
framebuffer update and a pending image decode. Both cases kept coverage
unchanged until the corresponding pixels were presented. TigerVNC's
message writer can carry desktop metadata within an update. The guest
still needs to derive geometry when xcompmgr paints. TigerVNC can
assemble a frame after a window's X11 geometry has changed and before
the compositor has painted the new position.
[TigerVNC framebuffer assembly](https://github.com/TigerVNC/tigervnc/blob/v1.15.0/common/rfb/VNCSConnectionST.cxx#L922-L1031)

The compositor experiment serializes rectangles from its own painted
stack into a reserved segment of the top row of the compositing pixmap.
One XCopyArea sends that segment and the damaged desktop together to
TigerVNC. noVNC's existing display flip commits the matching shelf
mask in the same browser callback. The prototype hides the reserved
row and keeps the original desktop dimensions and pointer coordinates.

A standalone TigerVNC and Chrome test observed matching pixels and
metadata at all 16 real X11 window positions. The same compositor
cross-built for ARM64 and ran in the real Docking preview. Both runs
per setting used that same image and compositor. Only the browser's
source of the visible mask changed.

| Paired Chrome window sweep | Separate mask | Mask from desktop frame |
| --- | ---: | ---: |
| Native moves presented | 32 | 32 |
| Sampled mismatched intervals | 16 | 0 |
| Longest sampled mismatch | 283 ms | 0 ms |

Both Chrome and graphical Firefox matched real browser screenshots for
window movement across the shelf, restacking, hiding and returning.
A separate paired comparison used the published r22 and the synchronized
candidate. After dropping the first Calendar open and close in each
session, the pooled median from button release to visible open was 89 ms for
r22 and 94 ms with synchronization. Close medians were 102 and 108 ms.
There were 12 warm opens and 12 warm closes per build. The medians
reversed rank between orders. The experiment supports steadier
window-overlap presentation. The Calendar measurements leave the
speed effect uncertain.

Chrome passed the usual live website tests in both motion settings.
Those covered Reset, GIF switching, cancellation and a persisted native
pin reorder. The candidate also passed native file drop and opened
Tour notes from Folder Stack in PCManFM. On the separate served URL,
graphical Firefox passed repeated Clock menus, Calendar, Folder Stack,
pacing during a native drag, reordered pins and the return to GIF.
All 18 website tests passed.

The experiment lives under `artifacts/live-work/rfb-coverage` on
longitude. Before using it as the default, measure sustained browser
and guest work and avoid rewriting the marker on unchanged compositor
paints. The separate loopback prototype reserves one clipped top row.

### Sending coverage only when the composed stack changes

The prototype copied the private coverage row on every compositor
paint. R23 reuses two XFixes regions and keeps the previous coverage
in the root framebuffer until its packet changes. A native X11 test
painted the same top-edge window twelve times. Stock TigerVNC
delivered twelve ordinary repaints with both builds. The prototype
sent twelve marker rectangles during those repaints and r23 sent
zero. Both sent matching metadata and pixels for all sixteen moves
in a separate overlap sweep.

R23 registers Docking's actual top-level X11 frame from the existing
coverage watcher. A distinct packet value identifies an unavailable
mask, so the browser can immediately use the latest mask from the
shelf stream. The native and reduced-motion sessions leave the
compositor marker disabled. The browser keeps the same 960×540
framebuffer and replaces the private pixels in the visible canvas
with the next row. The native shelf pose table matches r22 byte for byte.

The same pointer sweep ran twice in each of two Chrome sessions per
build. Each scan drove 200 hover moves in about 3.6 seconds. Counts
below are observed marker reads in the browser, and paint gaps are
the 95th percentile between calls to draw the shelf in each sweep.
Redraws can repeat existing pixels.

| Sustained hover metric | R22 | First synchronized prototype | R23 |
| --- | ---: | ---: | ---: |
| Marker reads per sweep | 0 | 39–45 | 0–2 |
| Median per-sweep p95 shelf paint gap | 24.5 ms | 23.6 ms | 24.8 ms |
| Browser animation-frame gap p95 | 16.7 ms | 16.7 ms | 16.7 ms |

The packaged r23 completed two 16-move sweeps with no sampled mask
and framebuffer disagreements, and screenshots matched after native
restacks and visibility changes in Chrome and graphical Firefox.
Both Chrome motion modes passed real pin reorder, Escape, applet
opening and Reset. The new website test also verifies that the
accelerated browser obtains coverage from VNC and that the marker
pixels stay hidden. There are 19 passing website tests.

In four native pin reorders per build, the Chrome pixel probe tracked
the orange Firefox drag image separately from shelf draw calls.
Each build yielded four distinct visible positions in one run, one in
one run, and none above the pixel threshold before release in two.
Every gesture reordered the real GTK pin and saved the final order.
Where four positions could be matched, median lag was 218 ms for
r22 and 217 ms for r23. The single-position measurements were 167
and 467 ms respectively. The samples are too sparse to establish a
drag response improvement. Reducing delay before the native drag
feedback appears is still open.

### Matching GTK feedback to held drag motion

The r23 diagnostic guest reported the root coordinates from GTK's
current drag event after each internal motion callback. A paired
Chrome driver kept the normal input cadence until GTK began the
drag. It then let the guest acknowledge a sent position before
releasing the latest held motion. The two trials used 120 and 165 ms
timeouts when an acknowledgement was missing, with a 36 ms minimum
between sends. Timer and button-release paths retained the final
held coordinates.
[GTK native drag event dispatch](https://github.com/GNOME/gtk/blob/gtk-3-24/gtk/gtkdnd.c#L986-L1038)

Each setting completed four real reorders with the exact final order
saved. The acknowledgement reached the browser about 1 ms after
the callback. The 120 ms version improved the first run, then lost
the improvement in reverse order.

| Median per gesture | Fixed 72 ms | Feedback with 120 ms timeout | Feedback with 165 ms timeout |
| --- | ---: | ---: | ---: |
| Browser motion to visible shelf | 255 ms | 287 ms | 430 ms |
| X event age when GDK read it | 53 ms | 68 ms | 149 ms |
| Release to GTK drag-end completion | 137 ms | 121 ms | 151 ms |

The fixed cadence stays in the preview. A separate join of twenty
unique fixed-cadence motion events measured 44 ms in the GTK
callback, another 44 ms from callback end to native publication,
2 ms from publication to receipt, and 11 ms from receipt to browser
paint. The stage medians describe distinct distributions.

### Reusing geometry during a pin reorder

The model change listener prepares a shelf geometry frame and updates
the native input region during a reorder. In r23 the drag handler
updated the cursor after that listener returned. The draw handler
compared the cached frame with the new cursor and rebuilt it.
Updating the cursor before the reorder lets the draw reuse the frame
the listener built for that motion. GTK keeps the actual input, model
order, and save on release.

Four real drags per setting, balanced by direction and run order,
measured the effects in an instrumented r23 guest.

| Median per gesture | Cursor after model change | Cursor before model change |
| --- | ---: | ---: |
| Geometry builds during shelf paints | 5 | 1 |
| Time inside those geometry builds | 76 ms | 14 ms |
| Geometry builds inside reorder listeners | 5 | 5 |
| Browser motion to visible shelf | 300 ms | 252 ms |
| Release to GTK drag-end completion | 153 ms | 170 ms |

Every gesture kept the same pin set and persisted its real final order.
The timing does not show a release speedup. Both methods use the
same 72 ms movement pacing and the same framebuffer coverage.

The r24 accelerated snapshot contains the geometry change. The guest
disk, reduced-motion snapshot, and native pose table match r23. Both
Chrome modes passed real GTK reorder, Escape, Calendar, Reset, and
GIF switching. Both Chrome overlap sweeps showed zero sampled
mismatches. Chrome and graphical Firefox passed native window movement,
restacking, visibility, and popup regressions. All 19 website tests
passed.

### Deferring duplicate overlap reads during a native drag

The compositor and browser continued to present synchronized coverage
while the instrumented r23 guest deferred its separate X11 overlap
refresh. During a native internal drag, the GTK watcher drained events
and remembered that it needed a refresh. Direct hover routing waited
for that refresh after release. The trial checked that browser
coverage was active before starting. The actual GTK reorder, fixed
pointer pacing, and saved order remained active in both settings.

| Median per gesture, four drags per setting | Refresh during drag | Defer until release |
| --- | ---: | ---: |
| Full X11 overlap reads during the drag | 3 | 0 |
| Time in the X11 overlap watcher during the drag | 96 ms | 9 ms |
| Browser motion to visible shelf | 277 ms | 228 ms |
| Release to GTK drag-end completion | 179 ms | 133 ms |
| Release to first completed overlap refresh | 249 ms | 168 ms |

Every gesture saved the exact GTK order. The delayed variant still
had a 531 ms sampled input-to-visible delay in one gesture. The
timings support removing the duplicate reads, and drag latency
still varies. This was a separate r23 trial. A release version needs
an explicit browser signal that frame coverage is available, and it
must end deferral when that coverage or the shelf stream disappears.

### Switching coverage source during a held drag

R25 uses an explicit signal from the browser before deferring overlap
reads. The guest only defers during an internal GTK pin drag and
keeps draining X11 events. It refreshes after release before accepting
accelerated hover against any stale geometry. If framebuffer coverage
disappears, the browser keeps the last mask and requests a fresh
one with a matching request ID. GTK resumes immediate overlap reads
at that point. A guest that lacks the handshake keeps the ordinary
stream-based fallback.

The Chrome and graphical Firefox tests held a real pin reorder while
moving a separate native window over the shelf. Its coverage appeared
in the VNC frame without a matching change in the older shelf stream.
The tests then removed the X11 framebuffer marker and confirmed that
the fresh mask arrived with the same native drag still held. On
longitude the two first fallback requests took 16 ms and 41 ms
respectively, measured from the browser request to the new mask
arriving. Both found that later native window moves still covered
and uncovered the shelf. Chrome also restored and lost the marker
again, closed the shelf stream in a separate held drag, and tested a
guest without an advertised handshake. All scenarios preserved the real
GTK pin set and saved the same order as the live dock after release.

The release implementation was measured in the same instrumented r25
guest, with deferral enabled or disabled. Both runs used the r24
geometry reuse, fixed pointer pacing, and compositor coverage.
Each setting completed four live GTK reorders in mirrored order.

| Median per gesture | Duplicate reads active | R25 deferral |
| --- | ---: | ---: |
| Full overlap reads during the drag | 3 | 0 |
| Time in the overlap watcher during the drag | 139 ms | 11 ms |
| X event age when GDK read it | 100 ms | 55 ms |
| Pointer motion to visible shelf | 265 ms | 255 ms |
| Release to GTK drag-end completion | 105 ms | 107 ms |
| Release to first completed overlap refresh | 145 ms | 140 ms |

The slowest sampled gesture median with deferral was 475 ms. The
measured improvement is the reduction in duplicate overlap work.
Visible motion and release remain variable across individual gestures.

Both Chrome settings passed native reorder, Escape cancellation,
Calendar, reset, and the GIF switch. Graphical Firefox passed real
Clock menus, Calendar, Folder Stack, native reorder, and the GIF
switch. Chrome also verified Folder Stack in PCManFM, the next click
after drag release, shelf-stream recovery, and a native X11 file drop.
Its two 16-move overlap sweeps sampled zero coverage mismatches.
Native window movement, visibility, and restacking passed in both
browsers. All 19 website tests passed.

### Separating layout work from X11 drag-target lookup

Two follow-up Chrome trials used the r25 interaction with the same 960 × 540
guest and real GTK pin reorders. Each arm produced four gestures balanced
by direction and run order. The probe read Docking's D-Bus pin order and
verified the corresponding saved order after each release.

| Per-gesture median | R25 in layout trial | Reused layout |
| --- | ---: | ---: |
| Layout calls during drag motion | 22 | 14.5 |
| Time in geometry builder during drag motion | 243 ms | 201 ms |
| Pointer move to visible shelf | 521 ms | 429 ms |
| Release to native drag-end completion | 270 ms | 188 ms |

The layout trial reused the resting positions when there was no cursor and
allowed the same unzoomed insertion request to use the browser geometry cache.
Layout call counts fell across both run orders. The worst gesture median for
pointer-to-visible time was 907 ms with the reuse and 630 ms with r25. Both
arms ran with native timing hooks. The regular preview stays on r25.

A separate trial moved the real Docking window directly below the X11 root
with override-redirect, retaining Openbox for the other windows. This tests
whether GDK's extra work in the Openbox frame is material during a real drag.
The timings cover the last reply in the native GDK child-geometry batch at
offset `0x8bb08` and the matching browser-visible shelf frames.

| Per-gesture median | R25 managed dock | Override-redirect |
| --- | ---: | ---: |
| Time in final child-geometry batch replies | 141 ms | 20 ms |
| GDK event read to GTK callback | 30 ms | 18 ms |
| Pointer move to visible shelf | 334 ms | 313 ms |
| Release to native drag-end completion | 182 ms | 197 ms |
| Time inside Docking model-change callbacks | 139 ms | 146 ms |
| Time inside strut updates | 2.7 ms | 3.2 ms |

The topology change reduces a repeatable native wait. Its visible latency and
release results vary, and the trial covers Chrome drags only. The packaged
dock keeps its normal Openbox-managed window. Several model updates still
take more time in aggregate than the strut updates account for.
[GDK child-window query](https://raw.githubusercontent.com/GNOME/gtk/gtk-3-24/gdk/x11/gdkasync.c#:~:text=_gdk_x11_get_window_child_info)

The extra research archive `docking-live-r25-drag-followup.tar` contains
both diagnostic snapshots, raw measurements, capture and analysis scripts,
and a minimal native Docking patch for review against `fdece9c7`. See
`artifacts/live-work/drag-layout/README.md` after extracting it.

### Publishing a held-drag frame without forcing a GDK repaint

R25 asks GDK to process the queued window repaint after a native pin
changes slots. The candidate calls the same shelf draw path directly
once the browser owns the shelf and the socket can accept another
frame. GTK still owns the drag, model updates, input shape, and
persistence. A blocked shelf socket keeps the existing window update
path. The native reduced-motion snapshot and accelerated geometry
table match r25 byte for byte.

Eight Chrome reorders per setting used the same instrumented guest and
balanced both directions and test orders. Real D-Bus and saved orders
agreed on every gesture.

| Per-gesture median | R25 redraw | Direct draw |
| --- | ---: | ---: |
| Time in expedited redraw callbacks | 437 ms | 240 ms |
| Time publishing the shelf | 409 ms | 286 ms |
| X event age when GDK read it | 381 ms | 260 ms |
| Motion to matched visible shelf | 517 ms | 465 ms |
| Release to native drag end | 426 ms | 312 ms |

The native probe matched visible motion in seven of eight r25 gestures
and eight of eight direct-draw gestures. The r25 gesture without a
match was excluded from the motion-to-visible row.

A separate eight-per-build Chrome comparison used the packaged images
and browser-only sampling. The driver marked when distinct shelf
contents were drawn, with Cairo-generated identifiers normalized.
The first native drag contents omitted the dragged pin from the
usual eleven-icon shelf. All gestures persisted the new order.

| Per-gesture median | R25 | R26 candidate |
| --- | ---: | ---: |
| Visible updates during pointer motion | 9 | 7.5 |
| Longest visible gap during pointer motion | 419 ms | 396 ms |
| First native drag content after moving | 524 ms | 438 ms |
| First distinct shelf update after button-down | 38 ms | 173 ms |

The measured longest moving gap ranged from 230 to 635 ms in r25
and 248 to 517 ms in the candidate. The lower redraw work and shorter
median gap came with fewer visible updates while moving. The regular
preview continues to use r25. The r26 candidate and comparison are
available through the additional research archive on longitude.

All 19 website tests passed. Chrome accelerated and reduced-motion runs
verified pin reorder, Escape, Calendar, Reset, and GIF switching. Chrome
and graphical Firefox also passed the real applet and coverage checks,
including holding a native drag while framebuffer coverage went away.
Chrome recovered the native shelf after closing the shelf stream during
the drag. Both Chrome overlap sweeps captured 16 native moves with zero
sampled mismatches.

### Giving X11 input time between expedited shelf draws

GDK's X11 event source runs at the default GLib priority. R25 requests
its expedited drag draws at high priority. A follow-up kept the
direct draw from the r26 candidate and scheduled it at the same
priority as the X11 event source. Both methods left the native input
source, window shape, and persisted order intact.
[GDK X11 event source](https://raw.githubusercontent.com/GNOME/gtk/gtk-3-24/gdk/x11/gdkeventsource.c)
[GTK 3 event priority](https://raw.githubusercontent.com/GNOME/gtk/gtk-3-24/gdk/gdkevents.h)

The initial eight-gesture comparison measured 272 ms to visible
motion with high-priority direct draw and 242 ms with equal priority.
Release rose from 86 ms to 115 ms. All eight persisted the correct
order. A counterbalanced repeat added the r25 path, with six gestures
per setting and both drag directions.

| Per-gesture median | R25 | Direct at high priority | Direct at equal priority |
| --- | ---: | ---: | ---: |
| X event age when GDK read it | 49 ms | 48 ms | 41 ms |
| Motion to visible shelf | 237 ms | 233 ms | 236 ms |
| Matched shelf frames while held | 15.5 | 12.5 | 14 |
| Release to native drag end | 96 ms | 110 ms | 111 ms |

The initial visible-motion gain did not repeat. The equal-priority
path stayed experimental. The follow-up archive is
docking-live-r26-drag-priority.tar in artifacts/live-checkpoint on
longitude.

### Reusing decoded icon images in native drag frames

During a native drag, r25 renders the shelf and icons in each SVG.
The cached-image trial sends the same native icon positions through
the existing icon operations. The browser decodes the shelf background
and reuses decoded icon images. The second trial disabled browser
interpolation for these native frames to isolate the rendering change.

Four drags per setting covered both same-guest run orders. Every
gesture saved the observed pin order. The cached-image arm used the
icon operations for all its captured pre-release native drag frames.
The candidate snapshot's geometry table matches r25.

| Measure | R25 | Cached images without interpolation |
| --- | ---: | ---: |
| Median native shelf publication duration per frame | 30.7 ms | 22.4 ms |
| Matched events from pointer motion to shelf paint, pooled median | 242 ms | 198 ms |
| Matched visible feedback as a median across gestures | 263 ms | 251 ms |
| Matched shelf frames during held drag, per-gesture median | 11.5 | 14 |
| Release to GTK drag end, per-gesture median | 93 ms | 121 ms |

There were 19 exact event-to-paint matches in each arm. The slowest
release with cached images took 759 ms. The isolated code and sample
logs are in docking-live-r27-sprites-followup.tar. R27 packages this
change on top of r25 and has a separate comparison against the regular
preview.

#### Packaged cached-image results

Both run orders used the regular r25 and r27 assets without an
instrumented guest. Eight Chrome drags per build checked the real
D-Bus and saved order. The r27 probe also required the actual
native drag frame with ten cached icons in every gesture.

| Per-gesture median | R25 | R27 |
| --- | ---: | ---: |
| Distinct shelf updates while moving the pointer | 5 | 7 |
| Longest shelf update gap while moving the pointer | 481 ms | 586 ms |
| First visible actual drag contents after moving | 585 ms | 700 ms |

The longest gaps ranged from 245 to 1,152 ms in r25 and 278 to
1,020 ms in r27. R27 remains a comparison build. Both Chrome
modes passed native pin reorder and off-dock Escape cancellation.
Graphical Firefox verified the visible reordered pin and Escape
dismissal of the native Clock menu. Both browsers opened the real applets. Both overlap sweeps followed 16 native
window moves without a sampled compositing mismatch. Chrome and
Firefox recovered from losing compositor coverage during the drag.
Chrome also verified closing the shelf stream while the drag was
held. The regular preview continues to run r25.

The reduced-motion smoke test initially used the process IDs of
two running Docking launchers as a single path. The test now uses
the D-Bus session address inherited by the displayed X server.
It passed on the next full verification in both Chrome modes.
The packaged candidate archive includes the fixture update.

### Carrying the real drag image in the VNC cursor

The diagnostic guest copied the scaled pixbuf already given to GTK
into a native X11 cursor and kept the existing XI2 grab and native
drag result. The normal drag-image widget became transparent only
after the cursor regrab succeeded. TigerVNC sent the image through
the normal VNC cursor message. The browser used the decoded image
as its local CSS cursor, so pointer movement after activation has
no per-move framebuffer requirement.
[GTK creates the managed grab before drag-begin](https://raw.githubusercontent.com/GNOME/gtk/gtk-3-24/gtk/gtkdnd.c)

Chrome proved the orange Firefox icon became a 32 × 35 cursor with the
real native hotspot in four drags. In every cursor-arm gesture only
one distinct image update appeared while the button was held. The
image first reached the browser 243–482 ms after the press, with a
256 ms median. Graphical Firefox independently received the same
image, displayed the reordered real pins and returned to the normal
cursor after release. Chrome also exercised native Escape off the
dock, reset, GIF switching, and exact reorder persistence in the
diagnostic guest.

| Median per gesture, four per setting | Ordinary drag image | VNC cursor image |
| --- | ---: | ---: |
| VNC bytes including release and settling | 116,508 | 84,397 |
| Matched pointer movement to visible shelf feedback | 328 ms | 307 ms |
| Release to GTK drag end | 104 ms | 122 ms |

The shelf measurement is separate from the local cursor position.
The trial leaves noticeable waits before activation and before some
slot updates. The simple diagnostic uses one cursor image across
target states. The source, guest, raw Chrome runs and graphical
Firefox verification are in docking-live-drag-cursor.tar.

In two additional stock drags, the exact VNC cursor raster
and hotspot were identical over the shelf and after leaving it.
The packaged guest returned a fallback pointer resource for
GTK's default cursor name. The GTK cursor-surface accessor could
not give the prototype that raster. The follow-up instead reads the
actual pointer image from XFixes before compositing it with the pin.
[The XFixes cursor-image protocol](https://github.com/X11Libre/mirror.fdo.xorgproto/blob/master/fixesproto.txt)

The combined follow-up sampled the original 10 × 16 X11 pointer
with hotspot (1, 1) and retained it over the dragged pin. Chrome
received the combined 32 × 35 CSS cursor in two native reorders.
It appeared after 251 ms and 543 ms in those gestures. Both orders
persisted. Graphical Firefox received the combined image and reset
the cursor after release. The Chrome smoke test also verified
off-dock Escape, GIF switching, and native pin persistence.
The separate cursor preview on longitude now serves this combined
variant. The regular r25 preview remains available.

### Reusing warm geometry across pin orders

R28 evaluates three changes together. The browser draws native shelf
positions from the cached decoded images during an internal drag. The
VNC cursor carries the real GTK pin image. The guest also reuses a
warm layout when the window and theme inputs and each slot's size,
insertion factor, and zoom eligibility still match. The matching frame
binds the current DockItem object to each slot. A parity run compared
five rebound frames with ordinary geometry and checked every item's
object identity after a real saved reorder.

An isolated geometry trial across four real drags per mode reduced
median geometry compute per gesture from 212 to 116 ms. Including
lookup, the median fell from 241 to 164 ms. Median visible feedback
was 269 ms in both arms and release took 107 and 137 ms respectively.

With the cursor variant as control, the combined geometry and image
trial gave the following timings across four gestures per mode, in
both execution orders. Each gesture required a new native pin order
and verified the saved order.

| Median per gesture | Cursor control | Geometry and image reuse |
| --- | ---: | ---: |
| Matching pointer movement to visible shelf feedback | 356.2 ms | 285.7 ms |
| Incoming X event age at read | 178.5 ms | 127.8 ms |
| Shelf frames | 12.5 | 12.0 |
| Release to GTK drag end | 127.1 ms | 116.7 ms |

A follow-up probed seven hover positions after a saved reorder. The
control recovered no exact accelerated browser pose. The combined
candidate recovered the exact pose at one position on both attempts.

### Sending the movement that triggers GTK drag

This trial used small steps that crossed GTK's eight-pixel threshold.
Four gestures per mode covered both orders. Immediately sending the
crossing movement reduced the median wait in the browser from 42.9 ms
to under 0.1 ms. Movement to visible cursor changed from 144.2 to
137.0 ms as the rest of GTK startup varied. Median shelf feedback
and release both took longer. R28 keeps the original input pacing.

Tracing from the native press put about 32 ms of the median GDK
drag setup in synchronous X11 calls. This is distinct from the
time spent waiting for GTK to process the threshold motion.
[GTK drag threshold and startup implementation](https://raw.githubusercontent.com/GNOME/gtk/gtk-3-24/gtk/gtkdnd.c)

### Packaged r28 drag behavior

The uninstrumented guest passed the 19 website tests, the accelerated
and reduced-motion Chrome checks, and graphical Firefox. Both browsers
verified real applets, pin order, and native overlap. Chrome verified
off-dock Escape, removal, and dragging a native file into the shelf.
Each of two Chrome overlap sweeps saw 16 native moves with zero sampled
mismatches. Chrome and Firefox both recovered from losing synchronized
coverage mid-drag. Chrome also recovered after its shelf stream closed.

The Chrome comparison used four real, persisted reorders per version
in both execution orders. One r28 reorder showed no shelf update until
the button was released. The long gap coincided with repeated
full-width Hextile updates. The two first r28 drags received 625–825 kB
from VNC, versus 81–144 kB for the two first r25 drags.

| Median per gesture | R25 | R28 |
| --- | ---: | ---: |
| Distinct updates during pointer movement | 6.5 | 6.0 |
| Longest gap during pointer movement | 537 ms | 624 ms |
| First native drag frame after motion | 534 ms | 385 ms |
| Gestures with any held native frame | 4 of 4 | 3 of 4 |

The first-frame median includes the gestures with a native drag frame
before release. The worst moving gap rose from 583 to 1,152 ms.
The default preview remains r25.

### Queuing passive X11 key grabs during drag setup

An experiment used the same XI2 key registrations on GTK's original X11
connection and omitted the individual reply waits for a single pinned
GTK 3 call site that ignores the results. The probe observed 20 queued
requests in each experiment gesture and zero in the control.
Four real pin reorders per mode persisted and matched the model.
[GTK 3 X11 grab loop](https://raw.githubusercontent.com/GNOME/gtk/gtk-3-24/gdk/x11/gdkdnd-x11.c#L2510-L2558)

Median time spent waiting for X11 during GTK drag setup fell from
41.9 to 11.2 ms. Crossing the threshold to seeing the cursor improved
from 166.0 to 139.8 ms at the median. The slowest sample took 290.6 ms
with asynchronous requests and 221.7 ms in the control. R28 uses the
ordinary synchronous grabs.

### Keeping GTK's transparent drag window out of the compositor

The diagnostic used the native local cursor and hid the matching GTK
window after setting its shape empty. Both arms preserved all four real
reorders and restored the ordinary cursor. The first r28 sample's
625–825 kB bursts did not recur in either arm. The median longest moving
gap changed from 408 to 379 ms. The worst rose from 483 to 866 ms and
the median time to the first native drag frame rose from 371 to 424 ms.
R28 retains the ordinary window. The extra run is in
docking-live-r28-drag-window.tar.
[GTK 3 moves and raises the drag window on each drag motion](https://raw.githubusercontent.com/GNOME/gtk/gtk-3-24/gdk/x11/gdkdnd-x11.c#L2028-L2053)

Graphical Firefox independently parsed the packaged r28 cursor PNG
from its live canvas's CSS cursor. It saw a 32 × 35 image at hotspot
(16, 18), rendered the native reorder, and restored the ordinary
cursor after release.

### Repeating the first drag after each guest is ready

A counterbalanced Chrome comparison repeated the first drag across
fresh ready guests. All eight recorded r28 reorders matched the
native model and saved file. Seven r25 reorders did the same. The
eighth r25 run retained its initial pin order and stopped the driver,
so it contributes a failure count and no frame timing.

| Median of verified gestures | R25 | R28 |
| --- | ---: | ---: |
| Distinct updates while the pointer moved | 4 | 8 |
| Longest gap while the pointer moved | 574 ms | 452 ms |
| Worst moving gap | 1,160 ms | 633 ms |
| First native drag frame after movement | 654 ms | 378 ms |

The highest r28 VNC volume was 143 kB in the repeat. The 625–825 kB
bursts observed in the smaller paired comparison did not recur.
The median improvement coexists with pauses long enough to feel
during the drag. The first run and the failed native reorder are
included in docking-live-r28-first-drag.tar.

### Drawing the shelf during a confirmed GTK drag

R29 uses the standard native drag and cursor. Its guest checks the
live slot dimensions against the pose table and sends the resting
centers used by native insertion hit testing. The browser can then
advance the remaining icon images while GTK is handling the next
motion. The initial GTK drag frame enables this path. Live indicators,
active app highlights, badges, progress, and altered slot dimensions
keep the ordinary native drawing path. Native window coverage still
clips the local shelf. Covering the pointer or requesting a fresh
fallback mask disables local drag drawing.

In a counterbalanced Chrome trial, each rendering mode saved four
genuine pin reorders. With local drawing enabled, all nine slot
crossings after the first native plan started their local transition
on the next browser draw. A matched freshly received native plan
took about 306 ms per gesture at the median in that arm, or 319 ms
in the control. The browser timestamps the first Canvas draw in
each transition.

The first usable guest plan still arrived after a median 791 ms
in the local arm and 550 ms in the control. The plan path is shared
between modes. Both directions and two rapid drag reversals ended
with the same locally drawn, current GTK, and on-disk destinations.
Graphical Firefox independently observed 24 local shelf paints
while holding the real GTK drag, saw its new order, and restored
the ordinary cursor after release.

Across all eight Chrome gestures, the real cursor reached the browser
a median 491 ms before the first usable guest plan. At release, the
last held guest plan was one slot behind the correct local destination
in two of six local reorders. The next ordinary shelf frame arrived
185–440 ms after release. The early plan and release handoff trials
each target one of these waits.

Both Chrome modes passed the live browser check and the native
drop fixtures passed. Chrome and graphical Firefox verified native
window overlap and mid-drag coverage fallback. Each Chrome overlap
sweep covered 16 transitions without a sampled mismatch. The
independently restored r29 archive passed all 19 website tests.

### Drawing the first layout at native drag-begin

R30 asks the existing shelf drawer to publish after GTK identifies
the dragged item, before the first full GTK motion pass. A paired
Chrome trial saved four real reorders per build, covering both
directions and running the two builds in opposite orders.

| Median per verified reorder | R29 | R30 |
| --- | ---: | ---: |
| Movement to first usable guest plan | 651 ms | 298 ms |
| VNC drag cursor to first usable guest plan | 447 ms | 79 ms |
| Browser draws using local drag positions | 43.5 | 57.5 |

The first layout took 210–478 ms in r30. Chrome still spent time
waiting for GTK to confirm the drag and local drawing to become
eligible.

### Holding the local layout during native release

R31 keeps the last visible local destination on an ordinary shelf
release until the first non-drag frame, with a 600 ms timeout. Native
coverage continues to clip that frame. Keyboard input, pointer
cancellation, and blur discard the handoff.

Chrome saved all four real reorders in each build, including two
reversals. The r30 control painted a stale GTK slot twice after one
release. In r31, a reversal reached slot 4 locally while the last GTK
layout still showed slot 6. Eight local draws held slot 4 after
release, and GTK saved slot 4. No r31 release painted a stale native
slot in the sample. The first ordinary shelf frame arrived 222–384 ms
after release in r31.

### Warm hover and Calendar in the combined build

Graphical Chrome and Firefox each ran four sustained pointer sweeps
per build. An X11 sampler measured the orange Firefox icon in the
actual browser window. The gap row gives the median across sweeps
of each sweep's 90th-percentile time between visible icon changes.

| Warm interaction | R25 | R31 |
| --- | ---: | ---: |
| Chrome visible icon changes per sweep | 151 | 177 |
| Chrome visible icon gap | 36.5 ms | 34.2 ms |
| Firefox visible icon changes per sweep | 124 | 112 |
| Firefox visible icon gap | 50.8 ms | 52.8 ms |
| Chrome warm Calendar open | 108 ms | 163 ms |
| Chrome warm Calendar close | 138 ms | 86 ms |

Calendar timing covered six repeat opens and closes per build.
Firefox hover changed little at the 90th percentile. Its longest
sampled motion gap was 136 ms for r25 and 134 ms for r31. These
tests help separate the improved drag interaction from the state
of ordinary hover and applet feedback.

The r31 checkpoint passed all 19 website tests, both Chrome
interaction modes, and graphical Firefox. The Chrome overlap
sweeps each recorded 16 transitions without a mismatched sample.
Both browsers recovered after losing coverage during a held drag.

### Sending the native drag confirmation ahead of the first picture

R32 sends a small confirmation as GTK identifies the drag source.
The browser can use the last decoded shelf image when its slot order
matches the guest's live slots. It removes the GTK-selected image
from that first layout and uses the native pose table for movement.
The next full GTK frame supplies the ordinary drag plan.
The query option earlySignal=0 exercises the same guest and browser
path with the early confirmation disabled.

| Chrome, four saved native reorders per mode | Disabled | Enabled |
| --- | ---: | ---: |
| Median movement to first local draw | 404 ms | 178 ms |
| Range | 330–520 ms | 157–392 ms |

The browser accepted all four enabled messages and used the cached
frame for four to ten draws before the first full layout. Within
each enabled gesture the early draw beat the full guest frame by
68–164 ms. These timings measure the start of Canvas drawing.

Motion to the GTK movement threshold took a median 39 ms in
these eight traces. The median threshold-to-RFB-send time was
36 ms. From that send to the native signal reaching the browser
took 135 ms, with a 72–305 ms range. The timings describe separate
distributions.

Standard and reduced-motion Chrome passed the core interaction
checks. Graphical Firefox observed four paints using the early
confirmation, displayed the actual reordered pins, and restored
the ordinary pointer before switching back to the GIF.

Across all eight r32 reorders there were zero sampled stale native
slot paints after release. Four reorders rendered the saved local
slot again while awaiting the ordinary guest frame.

The native file drop and covered-window tests passed. Each Chrome
overlap sweep recorded 16 transitions without a mismatched sample.
Chrome and graphical Firefox recovered from a missing marker during
a held drag. The restored r32 archive passed all 19 website tests.
The additional results are in docking-live-r32-browser-checks.tar.

### Moving the threshold-crossing message earlier

A same-guest Chrome test sent the movement that crossed the GTK
threshold without the normal pointer coalescing wait. It saved four
native reorders per mode.

| Median | Ordinary pacing | Immediate crossing send |
| --- | ---: | ---: |
| Threshold to browser send | 40.9 ms | 0.1 ms |
| Browser send to native confirmation | 168 ms | 195 ms |
| Threshold to first local draw | 217 ms | 201 ms |

One immediate-send gesture fell back to the full guest frame and
took 487 ms to draw. The native confirmation arrived without an
eligible decoded layout in that gesture. R32 keeps ordinary pacing
while the layout availability issue is addressed.

### Reusing the last verified layout for an early confirmation

A controlled Chrome check temporarily withheld the newest decoded
layout at pointer down. A recent layout, up to 500 ms old, was
eligible only when it had the current canvas dimensions and its
slot IDs matched the native confirmation.

All four recent-layout gestures painted early and saved their GTK
order. The same test using the current layout alone painted early
zero times. Median time to the first local draw fell from 313 to
211 ms, while the first full layout took 304 and 316 ms.

### Measuring Firefox SVG and Canvas during steady hover

Reusing Firefox's SVG animation objects yielded 122 median visible
icon positions per sweep, compared with 136 using the existing
animations. The median per-sweep 90th-percentile gap increased
from 48 to 51 ms.

In a separate comparison with the same guest and eight sweeps per
setting, Canvas gave 152 distinct visible icon positions per sweep
at the median. SVG gave 133. The median per-sweep 90th-percentile
gap dropped from 49 to 35 ms. The worst sampled gap dropped from
189 to 151 ms. Both tests used the actual graphical browser
window and the same icon pixel sampler.

### Checking the source pin at GTK button press

The native press hook returned the same source pin, screen
coordinates, and GTK threshold for eight saved Chrome reorders.
The median head start after both the press response and the
threshold crossing were available was 135 ms for a drag that moved
immediately. It was 158 ms when the test held the press briefly.

The next trial switches the browser to the cached layout only
after the verified press crosses that threshold. It keeps the
source visible and hands off to the ordinary GTK drag and its
authoritative ordering. All four preview reorders saved correctly.

| Same guest, four reorders per mode | Wait for drag-begin | Verified-press preview |
| --- | ---: | ---: |
| Median threshold to first draw | 206 ms | 31 ms |
| Range | 131–340 ms | 0–101 ms |
| Median press to first draw | 312 ms | 143 ms |

These are the start of browser Canvas operations. In the traced
preview gestures, GTK's actual drag-begin confirmation arrived
121–219 ms after threshold crossing. The ordinary browser input
and GTK reorder and save code continued to handle all four gestures.

The combined r35 build uses Canvas in Firefox and keeps drawing the
source slot until the native VNC cursor can take over. Graphical
Firefox sampled the rendered Firefox pin moving from x317 to x384,
and recorded five preview paints and two additional source paints
as the native drag began. A plain Calendar, Clock menu, or Folder
Stack click generated no press-preview paints.

The two ordinary r35 Chrome reorder traces saved correctly through
the native path. Both lacked a recent decoded layout eligible for
early drawing. The follow-up sends the native rendered shelf bounds
even when the latest hover matrices have yet to settle onto the
exact accelerated pose. This keeps the layout available during
animation and still verifies the native slot IDs.

Both Chrome modes and the 19 website tests passed, along with the
real file drop fixture, native window overlap, and marker fallback
in Chrome and graphical Firefox.

### Keeping the decoded layout eligible during hover animation

R36 sends the actual rendered shelf's left edge and width together
with the ordered pin IDs. The browser can retain that frame while
the hover transforms are between poses. It still matches the pin
order against the real GTK press and verifies the shelf dimensions.

Two held and two quick Chrome drags used the newest decoded layout,
saved the correct GTK order, and started drawing within 0–17 ms of
the threshold. The provisional arm drew the source pin until the
real 32 × 35 VNC cursor arrived. The traces showed one to three
intermediate source paints per gesture after GTK drag-begin and
before the real cursor, all with the source present.

### Repeated interaction and the first Calendar open

R36 saved all six native pin reorders in one Chrome guest. Each cycle
ran two hover sweeps and opened and closed the real Clock Calendar.
The first Calendar open took 688 ms after releasing the mouse button.
The later opens took 111–163 ms, with a 138 ms median. Later closes
took 60–140 ms, with an 86 ms median. The test compared the final
order from Docking's D-Bus service with its config file in each cycle
and checked that a Calendar click did not start a drag. Separate
Chrome tests dragged Terminal and Files in each direction and saved
the exact GTK order. Chrome and graphical Firefox passed the
coverage fallback tests. Chrome recovered when the shelf stream
closed while a pin was held.

R37 builds the drag cursor helper from its C source during motion
capture. The resulting native 32 × 35 VNC cursor was observed in
four saved Chrome drags and a graphical Firefox drag. Both Chrome
display modes passed the full native interaction test. Chrome and
Firefox passed window overlap, applet and coverage recovery checks.
Two Chrome overlap sweeps sampled 16 native window transitions each
with zero mismatches. An independent restore of the r37 archive
passed all 19 website tests.
One earlier Chrome trace saved the correct order while its last
captured held-drag plan was still behind. Four paired reorders per
build then passed in r36 and r37. Six more r37 quick and held
releases verified both the persisted order and the rendered pin
pixels in the corresponding slot.

The next tests used three fresh Chrome restores per build in each
comparison, alternating the run order. Timing ends at the
first visible native Calendar pixels on the desktop Canvas. The
probe also checked the X11 window ID before and during the first
open and verified that the warmup caused no visible Calendar at boot.

| Experiment and median | R37 control | Prepared Calendar |
| --- | ---: | ---: |
| R38 mapped offscreen, preview readiness | 3,310 ms | 4,275 ms |
| R38 mapped offscreen, first Calendar open | 864 ms | 193 ms |
| R39 prepared then hidden, preview readiness | 3,408 ms | 4,271 ms |
| R39 prepared then hidden, first Calendar open | 806 ms | 571 ms |

The r38 snapshot retained the painted GTK window offscreen. The
r39 snapshot unmapped the same window before capture and mapped it
when the visitor opened the Calendar. The published r37 candidate
keeps the existing Calendar behavior because both experiments
added nearly a second to preview readiness.

### Native menus and Folder Stack on r37

Current Chrome results use the real desktop canvas on the uninstrumented
r37 preview. Each surface had one initial open and five repeat opens.
The start marker is the browser's RFB button-up message.

| Visible open | First | Warm median | Warm range |
| --- | ---: | ---: | ---: |
| Clock menu | 867 ms | 466 ms | 318–840 ms |
| Dock menu | 458 ms | 307 ms | 302–365 ms |
| Folder Stack | 597 ms | 288 ms | 267–486 ms |

The diagnostic snapshot traced the GTK release handler, popup widget
lifecycle, X11 Damage, and TigerVNC sends. It used seven warm opens
per surface. The best clock RTTs were 0.87 and 1.16 ms.

| Warm median | Clock menu | Dock menu | Folder Stack |
| --- | ---: | ---: | ---: |
| Browser release to GTK handler entry | 34 ms | 5 ms | 13 ms |
| Entire GTK release handler | 192 ms | 245 ms | 71 ms |
| Build GTK menu rows | 30 ms | 36 ms | — |
| Matching RFB send to rectangle decode | 6 ms | 2 ms | 4 ms |
| Rectangle decode to visible pixels | 5 ms | 7 ms | 6 ms |

The first Folder Stack GTK paint preceded visible pixels by 160 ms
in the warm trace. Across all eight opens, the matching X11 Damage
arrived 79 ms after the first paint at the median. The compositor
queued its copy 0.5 ms after Damage receipt and the VNC send followed
the copy request by 66 ms. Several successful opens painted two GTK
frames before enough native pixels appeared. None sent a full-width
shelf rectangle.

Graphical Firefox stayed in the same guest for six mixed cycles. Each
cycle swept the pointer, opened and closed the Calendar, Clock menu and
Folder Stack, and verified the persisted pin order. Opens took 203–264
ms for Calendar, 459–610 ms for the Clock menu, and 539–625 ms for
Folder Stack. These timings include WebDriver and sampling. A real
GTK drag before the cycles moved the pin to x384. An inverse drag at
the end returned the pin to x318 and restored the original saved order.

### Keeping identical Folder Stack layouts between opens

Closing Folder Stack dropped a layout even though the existing cache
key contains the owner, icon size, and freshly read content signature.
The control rebuilt the stack layout on each warm open. The retention
trial let the existing bounded cache match the newly read content.
It continued to refresh folder data during open and when the native
directory monitor received changes.

A second arm applied only the existing per-card reveal animation
by setting the GtkRevealer duration to zero. The comparison also
included both changes together. Each run order used six measured
opens per setting after discarding the first open in each block.

| Median in both run orders | Control | Keep layout | One reveal | Both |
| --- | ---: | ---: | ---: | ---: |
| Visible open, control first | 295 ms | 282 ms | 269 ms | 284 ms |
| Visible open, combined first | 347 ms | 271 ms | 356 ms | 287 ms |
| Release handler, control first | 77 ms | 53 ms | 65 ms | 54 ms |
| Release handler, combined first | 84 ms | 57 ms | 60 ms | 52 ms |

Retaining the layout removed all 12 warm layout rebuilds in its two
runs. R40 keeps the original reveal animation and retains the layout
in the motion snapshot. The disk and the reduced-motion snapshot
match r37.

The regular r37 and r40 snapshots ran in opposite orders in Chrome,
with five warm opens per run. The warm medians went from 315 to 285 ms
and from 369 to 335 ms. The first opens in the two pairs took 826 and
979 ms for r37 and 987 and 1,275 ms for r40.

Both Chrome modes passed the website interaction check. Graphical
Firefox passed six repeated hover, Calendar, Clock menu, and Stack
cycles and restored the visible pin and saved order. Chrome verified
that a real folder rename appeared on reopen and that a second rename
while open refreshed the label. Clicking the updated card opened the
renamed folder in PCManFM. All 19 website tests passed.

Independent X11 capture observed no missing Firefox icon pixels in
four graphical sweeps per browser and build. Excluding the first
sweep, the median 90th-percentile change intervals were 33.9 and
34.1 ms in Firefox and 34.7 and 19.8 ms in Chrome. This comparison
ran one session per browser and build. The native hover pose tables
match byte for byte.

### Reusing the Cairo surface within one Stack icon draw

GDK converts the same pixbuf to a Cairo image when painting the
card shadow and again when painting the icon. Reusing the first
source surface for the second paint reproduced the same pixels in
18 guest cases covering RGB and RGBA, scaled icons, and fractional
rotations. Four timed blocks per arm compared 432 draws, including
scaling and both paints. The median fell from 2,265 to 2,140 ms, or
0.29 ms less per icon in the isolated test. R40's full popup uses
the existing drawing code.
[GDK 3 pixbuf drawing source](https://raw.githubusercontent.com/GNOME/gtk/3.24.49/gdk/gdkcairo.c)

### Retaining the native context menu rows

The r40 trace buffers GTK and X11 call timings in memory and dumps
them after the last click. It covers eight warm opens per menu.
Both native seat grabs succeeded in every observed popup. The two
grabs together took about 19 ms at the medians. The interval between
the first grab and placement took 75 ms for the Clock menu and 91 ms
for the Dock menu. Captured X11 reply waits accounted for 2.0 and
1.3 ms of those intervals. GTK prepares the actual popup window and
runs layout before placing it.
[GTK 3 popup and layout source](https://raw.githubusercontent.com/GNOME/gtk/3.24.49/gtk/gtkmenu.c)

The trial retained GTK menu rows when their visible state and actions
matched. It left GTK placement, both grabs and popup dismissal in
place. Both run orders used six warm samples per setting and menu
after discarding the first open of each block.

| Warm median | Rebuild Clock rows | Retain Clock rows | Rebuild Dock rows | Retain Dock rows |
| --- | ---: | ---: | ---: | ---: |
| Visible, rebuild first | 330 ms | 232 ms | 381 ms | 179 ms |
| Visible, retain first | 350 ms | 279 ms | 381 ms | 172 ms |
| Native popup call, rebuild first | 140 ms | 60 ms | 191 ms | 64 ms |
| Native popup call, retain first | 160 ms | 73 ms | 191 ms | 54 ms |
| First grab to placement, rebuild first | 82 ms | 10 ms | 124 ms | 14 ms |
| First grab to placement, retain first | 92 ms | 10 ms | 121 ms | 8 ms |

The slowest retained Clock sample still took 828 ms. The GTK popup
call on that sample finished within the retained arm's 55–81 ms
range. Menu row construction was absent on all retained warm opens.

### Forcing the first native menu paint

On r40, GTK map to the first completed native paint occupied about
100 ms in the warm trace. A separate paired trial either flushed the
X11 display after showing the menu or asked GTK to paint the mapped
menu immediately before flushing. Each run order used five warm
samples per setting and menu.

| Release to visible, median | GTK schedule | Display flush | Immediate paint |
| --- | ---: | ---: | ---: |
| Clock, GTK schedule first | 442 ms | 346 ms | 302 ms |
| Clock, immediate paint first | 302 ms | 337 ms | 337 ms |
| Dock, GTK schedule first | 401 ms | 370 ms | 294 ms |
| Dock, immediate paint first | 306 ms | 357 ms | 359 ms |

R41 keeps GTK's own schedule. The paired gains above depended on
run order.
[GDK's synchronous update API](https://docs.gtk.org/gdk3/class.Window.html)

### Reopening both menus in the packaged r41 guest

R41 retains one native GTK menu each for Clock and Dock. The Clock
key uses the current preference, alarm, icon, and lock state. The
Dock key includes the current insertion position and installed
applet pins. Closing after visiting Add Applet releases the populated
submenu so the next visit can build its current catalog. Other dock
items keep their ordinary native menu lifecycle.

Four fresh Chrome restores per workload compared r40 and r41 in
opposite orders. Each comparison used five warm opens per run and
menu. Times start at the browser's RFB button-up message and end at
visible desktop pixels.

| Warm median, r40 then r41 | Clock, first order | Clock, reverse order | Dock, first order | Dock, reverse order |
| --- | ---: | ---: | ---: | ---: |
| Consecutive opens | 325 → 226 ms | 342 → 290 ms | 326 → 171 ms | 322 → 223 ms |
| Alternating Clock and Dock | 322 → 305 ms | 395 → 321 ms | 356 → 363 ms | 382 → 304 ms |

Chrome matched distinct native X11 window IDs for the Clock and Dock
and verified that each was reused across intervening opens of the
other. It changed and restored the stored Clock preference, dismissed
menus with Escape and outside clicks, added Calendar through both GTK
submenus, and inserted separators at two distinct click positions.
Both Chrome modes passed the live website test. Graphical Firefox
passed six mixed cycles and restored the exact visible and saved
pin order. All 19 website tests passed.

### Delayed Clock clicks before GTK input dispatch

The 828 ms outlier in the rows-first trial spent 533 ms between
the X server timestamp and Docking's release handler. The X server
stamped the input within 1 ms of the browser send.

A new r41 trace matched all 36 real right-button releases by their
XInput timestamps. Browser send to X server took less than 1 ms
at the warm median. The X server to GDK input read took 21 ms for
Clock and 2 ms for Dock. Once read, delivery through GTK to Docking
took about 6 ms and 4 ms respectively. The 533 ms outlier did not
recur. Four warm Clock clicks took 52–106 ms before the native input
read. All four overlapped two consecutive shelf draws. The recorded
X11 reply waits before the input read accounted for less than 1 ms.

### Giving queued X11 input a turn before another shelf draw

The separate trial deferred at most one consecutive accelerated
shelf draw when GDK reported pending events. The next draw still ran
and GTK continued to own pointer input. The experiment left held
internal drags on their existing path. Both run orders compared
eight warm opens per setting and menu in the same running guest.
All 80 right-button releases matched their native input timestamps.

| Warm median | Standard Clock | Deferred Clock | Standard Dock | Deferred Dock |
| --- | ---: | ---: | ---: | ---: |
| X server to XInput read, standard first | 42 ms | 4 ms | 2 ms | 2 ms |
| X server to XInput read, deferral first | 15 ms | 3 ms | 2 ms | 3 ms |
| Release to visible, standard first | 226 ms | 211 ms | 197 ms | 179 ms |
| Release to visible, deferral first | 196 ms | 197 ms | 182 ms | 187 ms |

Clock input reached GDK sooner in both run orders. The end-to-end
benefit appeared in one order. R41 continues to use the existing
shelf scheduling. The raw traces and test source are in
docking-live-r41-shelf-draw-research.tar.
[GDK X11 pending-event check](https://raw.githubusercontent.com/GNOME/gtk/3.24.49/gdk/x11/gdkdisplay-x11.c#L1849-L1853)

### Publishing the browser shelf once per GTK paint

The shelf publication trace found no byte-equivalent normalized
packets in eight overlapping warm Clock publications. Each of the
four warm releases delayed in that trace had two adjacent native
draws. Docking requested the first draw and logged no new request
before the second.

A separate frame-clock trace found the same clip sequence for ten
warm Clock releases delayed before GDK read their XInput event. GTK
painted the preview's one-pixel invalidation at (480, 109) and
then the entire 960 × 125 shelf within the same frame-clock tick.
The one-pixel invalidation already renders a complete SVG for the
browser. Two consecutive callbacks can publish different packets
because each callback runs the renderer again.

Canceling a stale redraw timer had zero opportunities to act in
the candidate runs. Across both orders there was one pending timer
at the start of 100 draw callbacks, in the standard arm. A separate
exact backdrop cache reached zero eligible paints and zero hits
under the same menu workload. The median socket send and GTK input
region update each cost less than 1 ms in the traced warm pairs.
These measurements support removing a redundant shelf publication.

The same-guest Chrome trial retained both GTK callbacks and skipped
the second browser publication only when the frame clock, shelf
geometry, render state, and draw revision matched. Active drag and
hide transitions used the existing path. The condition held for
ten pairs in the standard-first run and six in the reverse run.
Each group had eight warm clicks per menu.

| Warm median | Standard Clock | One publication Clock | Standard Dock | One publication Dock |
| --- | ---: | ---: | ---: | ---: |
| X server to XInput read, standard first | 43.0 ms | 4.2 ms | 2.9 ms | 3.2 ms |
| X server to XInput read, candidate first | 14.5 ms | 4.5 ms | 2.3 ms | 2.3 ms |
| Release to visible, standard first | 229.8 ms | 191.0 ms | 179.9 ms | 188.2 ms |
| Release to visible, candidate first | 225.7 ms | 207.5 ms | 203.2 ms | 190.0 ms |

The Clock median improved in both orders and the Dock results varied.
The one-pixel invalidation and SVG publication belong to the
accelerated website guest. The trace does not establish that the
same duplicate work occurs in the native desktop.

On longitude, restore the r41 source and assets before rerunning the
captures. Extract docking-live-r41-input-research.tar and
docking-live-r41-duplicate-shelf-paints-research.tar from
artifacts/live-checkpoint at the repository root. The second archive
includes the five capture and install variants, snapshots, raw traces,
and reports. From the repository root, run the saved comparison with
Node 24, Chrome and the installed website dependencies.

```sh
p=artifacts/live-work/popup-position
DOCKING_POPUP_SNAPSHOT="$p/r41-one-publication-trial.snapshot.gz" \
DOCKING_POPUP_SCENES=clock,background \
DOCKING_POPUP_VARIANTS=stock,single,single,stock \
DOCKING_POPUP_CYCLES=5 \
node "$p/probe-r41-input-path.mjs" > one-publication.log
python3 "$p/report-r41-input-path.py" one-publication.log
```

Use DOCKING_POPUP_VARIANTS=single,stock,stock,single for the opposite
order. Run one browser benchmark at a time on the same host.

The packaged r42 candidate passed the Chrome accelerated and native
paths, the six mixed graphical Firefox cycles, native menu actions, and
the overlap and coverage-loss suites. Four physical sweeps per browser
showed no missing icon samples. In the uninstrumented Chrome package,
each comparison had five warm opens per menu and used a fresh guest.

| Warm median, r41 to r42 | Standard first | Candidate first |
| --- | ---: | ---: |
| Clock menu visible | 226.6 → 265.1 ms | 220.1 → 255.3 ms |
| Dock menu visible | 157.0 → 187.0 ms | 206.4 → 174.0 ms |

One r42 Clock sample took 1,030 ms, with a 382 ms gap between the two
intersecting framebuffer updates. The packaged Clock results were
slower in both orders. R42 remains an experiment. The next preview
uses the r41 shelf scheduling.

Matching the last intersecting framebuffer rectangle by its RFB byte
offset in the two instrumented runs puts the warm median gap between
return from Docking's GTK menu call and the guest send at 85–102 ms
across scenes and settings. The matching send to browser rectangle
decode took 1–6 ms. The existing trace bounds the remaining delay
inside the guest. Timestamps from the retained menu's real GTK window
and its XDamage events can distinguish paint scheduling from
compositor and VNC work.

### Waiting for the first GTK menu paint on r43

The r43 trace matched all 32 button releases, menu maps, and first GTK
paints. Warm figures cover 15 opens of each native menu in Chrome.

| Median stage | Clock | Dock |
| --- | ---: | ---: |
| Button release to visible pixels | 251.7 ms | 188.9 ms |
| Docking menu handler | 66.3 ms | 68.5 ms |
| Menu handler return to first GTK draw | 45.6 ms | 42.9 ms |
| First GTK draw to after-paint | 21.0 ms | 19.9 ms |
| After-paint to matching guest framebuffer send | 21.1 ms | 25.9 ms |
| Guest send to browser rectangle decode | 3.9 ms | 1.2 ms |

One warm Clock open took 1,174 ms. GTK mapped the popup 132 ms after
release and returned from the handler at 176 ms. Its first draw began
at 1,114 ms. The early framebuffer update covered the menu bounds and
arrived before the native menu drew. The updated menu pixels appeared
27 ms after GTK completed its paint. The captured X11 and VNC events
show the stall before the first native draw.

A second run sampled Docking's main loop, a separate guest Python
process, and the browser frame loop. It matched the popup paints for
another 32 opens. During the warm wait for GTK to draw, the median of
the longest observed intervals was 113–114 ms in Docking's 50 ms
heartbeat, 53 ms in the separate guest process, and 17 ms in the
browser. The heartbeat interval can overlap menu construction and
the wait for paint. The second run had no one-second sample, so it
does not identify the cause of that outlier.

### Physical hover input and browser presentation on r43

A 120 Hz X11 sampler watched the actual Firefox icon pixels as the
pointer alternated between two positions. Each mode had 20 physical
steps per run order, with the same guest and browser per pair. An
early pointer event could update the browser artwork while regular
mouse events still handled the guest. Both browsers delivered the
early event. Visible motion results reversed with the order in both
browsers. No sampled icon disappeared. R43 keeps regular mouse input.
[Pointer Events specification](https://www.w3.org/TR/pointerevents3/#the-pointerrawupdate-event)

A second trial drew immediately when the ordinary hover event
arrived and no paint callback was pending. The test recorded when
the icons' Canvas transforms changed and when the visible pixels
changed. It kept the smoothing curve, native input, and window
coverage.

| Median input to sampled pixels | Chrome, first order | Chrome, reverse order | Firefox, first order | Firefox, reverse order |
| --- | ---: | ---: | ---: | ---: |
| Scheduled draw | 37.6 ms | 33.9 ms | 63.6 ms | 41.0 ms |
| Immediate draw | 38.9 ms | 36.5 ms | 44.5 ms | 62.1 ms |

The standard scheduled draw started within 1 ms of event dispatch at
the warm median. The draw itself took about 0.2 ms in Chrome and
1.5–1.8 ms in Firefox. The sampler saw the changed pixels 25–27 ms
after the draw in Chrome and 30–56 ms after the draw in Firefox.
Every measured step used the locally rendered native pose. The
time after drawing includes browser presentation, the X11 display,
and up to one sampling interval. R43 keeps the scheduled draw.

Restore r43 and extract docking-live-r41-input-research.tar before
running the saved captures from docking-live-r43-input-and-paint-research.tar.
The archive includes the reports, raw traces, instrumented snapshots,
and scripts. Use Node 24, Chrome, graphical Firefox, and the installed
website dependencies. Run browser benchmarks serially.

### One-shot GTK wake before menu paint

The trial added a single 20 ms GLib timeout after the native menu
opened. The callback recorded its arrival and left GTK's drawing
schedule intact. Stock and wake shared the same guest. Both run orders
included ten warm opens per menu and mode.

| Warm median | Clock, stock first | Clock, wake first | Dock, stock first | Dock, wake first |
| --- | ---: | ---: | ---: | ---: |
| Stock release to visible | 219.2 ms | 189.5 ms | 196.4 ms | 190.0 ms |
| Wake release to visible | 211.5 ms | 239.8 ms | 219.7 ms | 192.2 ms |
| Stock menu return to first draw | 39.7 ms | 46.0 ms | 44.5 ms | 47.8 ms |
| Wake menu return to first draw | 42.3 ms | 47.0 ms | 57.9 ms | 45.2 ms |

The callback ran during the usual wait for paint. It did not
consistently shorten that wait. A slow warm Clock sample appeared in
each mode across the reordered runs. R43 keeps the existing scheduler.
[GTK 3 frame clock](https://raw.githubusercontent.com/GNOME/gtk/3.24.49/gdk/gdkframeclockidle.c)

In the heartbeat run, the menu handler returned about 39 ms before
GDK's before-paint signal for Clock and 41 ms for Dock. From that
signal to the first GTK draw took about 2 ms. Openbox advertised
the ordinary window-manager sync request but did not advertise the
frame-drawn acknowledgement that GDK can wait for after painting.
[GDK X11 frame acknowledgement](https://raw.githubusercontent.com/GNOME/gtk/3.24.49/gdk/x11/gdkwindow-x11.c#L417-L426)

### Requesting low-latency Canvas presentation

The overlay requested the desynchronized Canvas presentation hint while
preserving the normal scheduled draw and window coverage code. The
Chrome context reported that it honored the hint. The Firefox context
reported false in both runs. Each block used a fresh restored guest and
20 measured physical steps.

| Chrome median | Stock, first order | Low latency, first order | Stock, reverse order | Low latency, reverse order |
| --- | ---: | ---: | ---: | ---: |
| Input to visible motion | 36.2 ms | 23.5 ms | 39.1 ms | 21.2 ms |
| After Canvas draw to visible motion | 27.2 ms | 12.1 ms | 25.4 ms | 13.6 ms |

The sampled icon remained visible in all four Chrome visits. The
standard direct draw clears the overlay and then draws its contents.
A complete offscreen frame lets the low-latency canvas present
the background, icons, and transparent cutouts together. The
atomic presentation needs its own timing and overlap checks.
[Chrome Canvas presentation guidance](https://developer.chrome.com/blog/desynchronized)

### Counting repeated hover coordinates during warm menu use

A same-guest Clock test compared 16 opens per setting. Each block
received one duplicate mouse event with identical guest coordinates.
Stock sent nine valid shelf-hover messages across its two blocks,
while suppressing duplicates sent eight. The two modes otherwise used
the same native input path. This workload gives little opportunity
for duplicate hover suppression to improve menu latency.

### Presenting a complete shelf frame on the low-latency Canvas

R44 uses the r43 guest image and snapshots. The browser draws the
shelf and transparent window cutouts to an offscreen Canvas only
when the visible context reports support for low-latency presentation.
A single copy presents the complete frame. Firefox retained the
direct Canvas path in the tested build.

| Chrome median | r43 first | r44 first |
| --- | ---: | ---: |
| r43 physical input to visible motion | 39.5 ms | 32.7 ms |
| r44 physical input to visible motion | 18.0 ms | 16.4 ms |
| r43 Canvas draw to sampled pixels | 27.3 ms | 27.2 ms |
| r44 Canvas draw to sampled pixels | 11.1 ms | 10.9 ms |

Each comparison used 20 repeated physical steps per build and order.
No sampled icon disappeared. In the first separate continuous sweep,
the estimated Chrome tracking lag was 24.5 ms on r43 and 29.5 ms on
r44. The median per-sweep 90th-percentile gap between visible position
changes was about 22 ms on r43 and 33 ms on r44. Firefox showed no
missing samples in either build. The 60 Hz sampler limits the
resolution of those continuous measurements.

The 120 Hz follow-up ran three physical sweeps per browser
visit and reversed the visit order. It compared the standard
presenter, the complete offscreen frame, the direct low-latency
canvas, and a CPU-backed offscreen canvas. The physical pointer
moved at 60 Hz in each sweep.

| Chrome, median per sweep | R43, first order | R44, first order | R43, reverse order | R44, reverse order |
| --- | ---: | ---: | ---: | ---: |
| Visible icon positions | 199 | 201 | 200 | 202 |
| 90th-percentile gap between visible changes | 26.1 ms | 26.2 ms | 26.1 ms | 26.1 ms |
| Estimated pointer tracking lag | 35 ms | 30 ms | 36 ms | 31 ms |

The tracking estimate aligns the measured icon trajectory to the
native pose table. No icon sample disappeared in the follow-up.
The CPU-backed variant showed fewer visible positions in one order.
R44 uses one complete offscreen frame and keeps the existing Canvas
when the browser declines low-latency presentation.

Chrome passed the accelerated and reduced-motion paths. Firefox
opened the real Calendar and folder and saved a valid 960 × 540
screenshot. Native menus, the GIF switch, pin persistence, window
overlap, and coverage loss passed. All 19 website tests passed.
The source and raw browser samples are in
docking-live-r44-handoff.tar on longitude.

R44 is available at [localhost:8144](http://127.0.0.1:8144/#try-docking).
The normal r43 preview remains at [localhost:8143](http://127.0.0.1:8143/#try-docking).

### Guest CPU count during warm popup opens

The same r44 site restored matched trace snapshots with two and three
virtual CPUs. Each run used seven warm opens per menu. The probe
checked the CPU count exposed to the guest. The native pose tables
matched byte for byte.

| Warm median | 2 CPUs first | 3 CPUs second | 2 CPUs second | 3 CPUs first |
| --- | ---: | ---: | ---: | ---: |
| Clock release to visible | 204.9 ms | 292.3 ms | 220.1 ms | 236.9 ms |
| Dock release to visible | 215.5 ms | 204.7 ms | 188.4 ms | 206.7 ms |
| Clock popup return to first draw | 45.4 ms | 56.3 ms | 46.9 ms | 48.0 ms |
| Dock popup return to first draw | 38.1 ms | 46.2 ms | 44.3 ms | 51.8 ms |

The three-CPU guest took longer to start the first GTK draw in both
orders and both menus. The trial ran on longitude with four host CPU
threads. The preview keeps two guest CPUs.

### Firefox Canvas layer hint

The Firefox test applied and removed the CSS transform optimization
hint on the same shelf Canvas. It kept the native pose, Canvas draw
code, and pointer events intact. Each order measured 20 physical pointer
steps per setting and used an independent X11 sampler.

| Median physical pointer step to visible motion | Standard first | Layer hint first |
| --- | ---: | ---: |
| Standard | 63.3 ms | 46.8 ms |
| Transform layer hint | 41.9 ms | 55.2 ms |

Draw-to-visible estimates changed in the same direction within each
order. The samples stayed visible. The gain reversed with order,
so the r44 Firefox presenter keeps its existing Canvas styles.
The CPU and Firefox results are in docking-live-r44-cpu-and-firefox-research.tar.
[CSS transform optimization hint](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/will-change)

### SVG processing during a slow native Clock menu open

A two-vCPU guest recorded 20 Clock and 20 Dock menu opens on the r44
site. The trace measured the main thread's CPU time, default GLib
polls, other polls, and selected X11 waits. On warm opens the median
from GTK popup return to first draw was 47.9 ms for Clock and 42.2 ms
for the Dock. The main thread spent 46.3 and 41.6 ms of those intervals
on CPU. The union of measured waits had a median of 1.2 ms in each
menu.

One warm Clock menu took 1,058.7 ms from pointer release to visible
pixels. Its popup return to first draw was 851.5 ms, with 821.3 ms
of Docking main-thread CPU time and about 1.1 ms of measured waits.
There was a 725 ms gap between two GLib polls that each requested a
zero-millisecond timeout.

A second run sampled native stacks every 11 ms of main-thread CPU time
during 40 Clock opens. It reproduced a 1,054.1 ms visible open, with
863.5 ms of Docking main-thread CPU time before first draw and 2.4 ms
of measured waits. The sampler captured 74 stacks in that interval,
including 27 whose active instruction was in librsvg and ten in Cairo.
Additional stacks showed librsvg reached through libxml2 and
GdkPixbuf through GIO. The sample confirms that SVG parsing and
rendering consume CPU during a slow open. The caller and asset names
still need tracing before changing what the guest caches or loads.

The two snapshots, build and probe scripts, raw traces, and reports
are in docking-live-r45-menu-cpu-research.tar. The running r44 guest
has no profiling hooks.

### Reusing the analog Clock layers

The packaged Clock loaded six bundled SVGs on every analog refresh.
The regular analog clock refreshes when the minute changes. Show Seconds
uses the same renderer every second. The exact GdkPixbuf binary put the
earlier GIO samples in content detection for the incoming image bytes.
Instrumenting the Clock renderer directly identified each decoded asset.

The cache retains the Cairo raster surfaces for the six immutable layers
by icon size. The hands are drawn on every frame between the same layers.
The cache holds up to 24 layer-and-size pairs. The native Cairo pixel
comparison matched exactly across seven sizes, four times, and both
seconds settings. The accelerated guest pose table matched r43 and r44
byte for byte.

The two Chrome stress runs enabled Show Seconds in both arms on the same
two-vCPU guest. Each arm contributed 16 warm Clock menu opens per order.
The 48-pixel clock decoded each of its six assets 37–38 times per stock
arm and once per cached arm.

| Median | Stock first, stock | Stock first, cache | Cache first, stock | Cache first, cache |
| --- | ---: | ---: | ---: | ---: |
| Analog render | 425.2 ms | 17.3 ms | 428.3 ms | 17.6 ms |
| Native popup return to first draw | 629.2 ms | 41.1 ms | 524.6 ms | 45.0 ms |
| Pointer release to visible menu | 821.4 ms | 205.4 ms | 738.4 ms | 219.4 ms |
| p90 pointer release to visible menu | 864.9 ms | 250.1 ms | 804.8 ms | 343.5 ms |

The trace saw 19 overlapping analog refreshes between popup return and
first menu draw in the stock arms, compared with three in the cache
arms. Ten stock opens in the first arm overlapped approximately
373–464 ms of analog rendering during that interval. The first cached
refresh still rasterizes the layers. The built snapshots warm the
Clock at startup.

A separate trial deferred the shelf publication until the menu's first
GTK paint. Only one of 72 native menu opens in the candidate arms
deferred a shelf frame. Clock medians went from 222.7 to 230.8 ms
and from 217.5 to 229.5 ms. The packaged build uses the existing
shelf scheduling.

R46 includes the Clock cache in both the accelerated and reduced-motion
guests. The source overlay and ready-to-serve assets are in
docking-live-r46-handoff.tar. Raw browser and native traces are in
docking-live-r46-clock-research.tar.

### Timing the remaining native menu latency on r46

A scratch snapshot from the packaged r46 image captured 20 native Clock
menu opens and 20 native Dock menu opens in Chrome. Both startup-only
samples were excluded from the warm figures below. The accelerated
pose table matched the packaged guest byte for byte.

| Warm median | Clock | Dock |
| --- | ---: | ---: |
| Pointer release to visible pixels | 205.6 ms | 186.7 ms |
| Docking menu handler | 73.9 ms | 69.2 ms |
| Popup return to first GTK draw | 44.8 ms | 43.0 ms |
| First GTK draw to after-paint | 23.4 ms | 20.2 ms |
| After-paint to matching guest send | 26.8 ms | 24.4 ms |
| Matching guest send to browser decode | 3.3 ms | 1.3 ms |
| Browser decode to visible pixels | 7.4 ms | 6.1 ms |

Warm opens ranged from 170.4 to 318.5 ms for Clock and 155.5 to
253.5 ms for Dock. The trace observed 35 native stack samples at the
instruction immediately following libc's clock_gettime syscall. Most
of those stacks go through GLib's main-context prepare and check code.

A C loop in the same two-vCPU guest measured a median monotonic clock
read at 788 ns and found no vDSO address in the auxiliary vector. A
separate native interposer counted a warm median of 941–943 monotonic
reads between GTK popup return and first draw, including the enabled
tracing hooks. At the measured per-call cost that accounts for about
0.74 ms. The guest's ARM virtual counter read took about 205 ns. Its
offset relative to CLOCK_MONOTONIC changed by about 997 ms during 39
25 ms sleep intervals, which rules it out as a substitute for GTK's
monotonic wall time in this runtime.

### Transferring a complete shelf bitmap in Firefox

The test drew the regular live shelf and cutouts into an OffscreenCanvas,
then transferred one ImageBitmap to the visible canvas. Each Firefox
session alternated this path and its standard Canvas presenter. A
physical pointer moved the same icon, and an independent 120 Hz X11
sampler recorded the visible pixels. The benchmark measured 20 steps
per mode in each run order.

| Pointer step to visible motion | Standard first, standard | Standard first, bitmap | Bitmap first, standard | Bitmap first, bitmap |
| --- | ---: | ---: | ---: | ---: |
| Median | 53.7 ms | 48.0 ms | 44.7 ms | 57.5 ms |
| p90 | 79.6 ms | 94.1 ms | 60.7 ms | 79.7 ms |

All pointer steps matched a visible change. Missing icon samples were
confined to the initial group in each visit and occurred with whichever
path opened first. The higher p90 in both trial orders rules out the
bitmap presenter as a general Firefox improvement.
[HTML ImageBitmap rendering semantics](https://html.spec.whatwg.org/multipage/canvas.html#the-imagebitmaprenderingcontext-interface)

### When GTK creates the first menu paint sources

The next trace recorded when GDK named each frame-clock source and when
the mapped menu emitted its first before-paint signal. It observed two
paint sources in every warm open across both tested native menus. Under
the standard priority, GDK created the first source 25–28 ms after the
popup call returned and the second source 33–37 ms after return. The
second source was eligible about 7 ms before the menu's before-paint
signal. The source names identify their role in the frame clock. They
are shared across GDK windows, so the trace cannot assign each source
to a particular window.

The trial raised the new paint sources' GLib priority from 120 to 1
during menu opening. The native X11 event source kept its higher
priority. Each order and arm measured ten warm opens per menu.

| Warm median | Standard first, standard | Standard first, raised | Raised first, standard | Raised first, raised |
| --- | ---: | ---: | ---: | ---: |
| Clock release to visible | 220.2 ms | 194.3 ms | 198.5 ms | 240.5 ms |
| Dock release to visible | 194.4 ms | 219.8 ms | 214.7 ms | 188.4 ms |
| Clock popup return to first draw | 48.9 ms | 46.0 ms | 45.5 ms | 49.3 ms |
| Dock popup return to first draw | 41.3 ms | 44.3 ms | 44.4 ms | 42.7 ms |

The visible result reversed with run order for both menus. The measured
delay before source creation accounts for most of the pre-paint interval.
[GDK frame-clock source scheduling](https://github.com/GNOME/gtk/blob/3.24.49/gdk/gdkframeclockidle.c#L269-L305)

Calling only GTK's normal queue_draw on an already mapped menu produced
a second paired comparison, with ten warm opens per arm and menu. This
test let the existing frame clock schedule and execute the draw.

| Warm median | Standard first, standard | Standard first, queued | Queued first, standard | Queued first, queued |
| --- | ---: | ---: | ---: | ---: |
| Clock release to visible | 231.3 ms | 194.3 ms | 205.2 ms | 253.5 ms |
| Dock release to visible | 196.1 ms | 189.5 ms | 190.3 ms | 178.7 ms |
| Clock popup return to first draw | 46.9 ms | 41.5 ms | 41.8 ms | 51.0 ms |
| Dock popup return to first draw | 45.1 ms | 44.0 ms | 40.8 ms | 45.3 ms |

An earlier visible Dock menu did not coincide with a repeatable gain in
native draw timing. Every warm open still created two paint sources.
The first source's median creation time was at least 23 ms after GTK
popup return. The queued draw arm registered both sources later in the
reverse-order trial. The next trace needs to link
each source to its frame clock and the X11 event or GTK callback that
requested paint.

The raw captures, observer source, paired Firefox run, and reports
are in docking-live-r47-latency-research.tar on longitude.

### The native menu waits for its X11 MapNotify

The trace matched the GLib source that emitted the first GTK
before-paint signal by source ID and GdkFrameClock pointer. All 28
warm Clock and Dock opens scheduled that source while GDK translated
the X11 MapNotify for the menu's own toplevel. The event thaws the
toplevel's updates. An explicit redraw while updates are frozen can
leave the request waiting for the same event.

| Warm median in the instrumented r46 guest | Clock | Dock |
| --- | ---: | ---: |
| Popup return to creation of the menu's paint source | 43.5 ms | 39.7 ms |
| Source eligible to before-paint | 7.9 ms | 8.2 ms |
| Popup return to first draw | 56.7 ms | 50.1 ms |
| Raw X11 events read from return through scheduling | 30 | 30 |
| GDK events delivered from return through scheduling | 15 | 15 |

The other paint source belonged to GTK's offscreen pointer and
keyboard grab transfer window. GTK makes a separate 10×10 input-only
window and takes the first grab there before mapping the menu. The
X11 trace matched the transfer window's creation and first map by XID.
Thirteen of the raw events per open were property notifications for
that auxiliary window. The trace also saw unmap, destroy, map,
configure, and expose traffic around the native open.
[GDK MapNotify handling](https://github.com/GNOME/gtk/blob/3.24.49/gdk/x11/gdkdisplay-x11.c#L838-L856)
[GTK grab transfer window](https://github.com/GNOME/gtk/blob/3.24.49/gtk/gtkmenu.c#L3116-L3166)

### Reducing notifications during construction of the grab window

The trial removed PropertyChangeMask only during construction of
GTK's 10×10 offscreen input-only transfer window. It restored the
original mask immediately before XMapWindow. The actual properties,
GTK placement, and X11 grabs were part of both arms. The two run
orders measured 12 warm opens per menu and arm.

| Warm median | Standard first, standard | Standard first, quiet | Quiet first, standard | Quiet first, quiet |
| --- | ---: | ---: | ---: | ---: |
| Clock release to visible | 209.5 ms | 214.0 ms | 203.6 ms | 238.8 ms |
| Dock release to visible | 220.7 ms | 195.9 ms | 187.4 ms | 189.2 ms |
| Clock popup return to paint source | 42.3 ms | 33.7 ms | 36.5 ms | 41.9 ms |
| Dock popup return to paint source | 36.6 ms | 31.9 ms | 36.3 ms | 32.0 ms |
| Transfer-window property notifications per open | 13 | 0 | 13 | 0 |

The paint source still came from the visible menu's own MapNotify
in both arms. The Dock source arrived 4–5 ms earlier in both orders.
End-to-end timings varied, and the Clock's pre-paint timings reversed
with run order.

### Reusing GTK's offscreen grab window

This trial kept an invisible window after GTK unregistered it from
a closing menu. It hid the window on each close and let GTK map and
grab it again on the next open. The paired runs alternated stock
and reuse blocks and discarded the first open of each block. Every
warm reuse sample used the previous native window. A reused window
generated two property notifications, down from thirteen for a new
window.

| Warm median | Standard first, standard | Standard first, reuse | Reuse first, standard | Reuse first, reuse |
| --- | ---: | ---: | ---: | ---: |
| Clock release to visible | 218.6 ms | 195.1 ms | 234.2 ms | 208.6 ms |
| Dock release to visible | 237.3 ms | 218.0 ms | 198.6 ms | 202.6 ms |
| Clock popup return to first draw | 44.8 ms | 39.1 ms | 51.0 ms | 42.4 ms |
| Dock popup return to first draw | 46.0 ms | 39.5 ms | 42.6 ms | 48.8 ms |

The Clock median improved by 23.5 and 25.6 ms. Its visible p90 fell
from 252.9 to 222.1 ms in the first order and rose from 260.8 to
269.3 ms in reverse. The Dock results varied with order.

A follow-up kept the transfer window mapped offscreen after successful
grabs first on that window and then on the exact XID of the visible
GTK menu. The trace verified both steps on every warm reuse. The
mapped version reduced transfer-window property notifications from
13 to one. The Clock median fell from 229.2 to 223.9 ms and from
217.5 to 204.5 ms. The Dock median fell from 207.6 to 205.2 ms in
one order and rose from 209.0 to 217.0 ms in reverse. The hide-on-close
version produced the larger Clock improvement and was selected for
a separate comparison using clean packaged guests.

The four snapshots, source, and measurements are in
docking-live-r48-native-map-research.tar on longitude.

### Comparing the packaged Clock grab-window reuse

R49 uses the uninstrumented guest and scopes the reuse to the Clock
context menu. The GDK shim holds one reusable invisible window,
unmaps it on close, and lets GTK open it before transferring both
device grabs to the visible menu. The original GTK code performs
placement, action dispatch, and dismissal.

Four fresh Chrome sessions compared the packaged R46 and R49
previews in both visit orders, with nine warm opens per build and
menu. Each value measures the browser's button release to visible
menu pixels.

| Warm measurement | R46 first, R46 | R46 first, R49 | R49 first, R46 | R49 first, R49 |
| --- | ---: | ---: | ---: | ---: |
| Clock median | 250.3 ms | 187.4 ms | 270.5 ms | 214.8 ms |
| Clock p90 | 336.9 ms | 270.2 ms | 318.9 ms | 257.8 ms |
| Dock median | 190.8 ms | 190.1 ms | 173.1 ms | 186.2 ms |
| Dock p90 | 231.3 ms | 238.0 ms | 212.2 ms | 273.5 ms |

Chrome and Firefox passed native menu, dismissal, and preview
checks. The Chrome lifecycle check observed the same input-only
window across repeated opens and confirmed its unmapped state
after Escape.

The alternating-menu comparison used 15 warm opens per menu and
build in two fresh Chrome guests. Clock fell from 232.0 to 202.8 ms
at the median, with p90 rising from 287.8 to 323.9 ms. Dock fell
from 188.8 to 174.3 ms at the median and from 225.1 to 216.9 ms
at p90. This workload showed a median Clock gain with variable
tail latency. Both browser paths retained the normal GIF switch,
pin ordering, Tour files, and Screenshot behavior.

The native menu source, clean-build timings, and all four deployable
guest assets are in docking-live-r49-handoff.tar on longitude.

### Shelf PNG encoding on the slowest Clock menu open

A fresh Chrome guest ran six ten-open batches alternating the Clock and Dock
menus. The trace matched the visible menu's X11 MapNotify to its first GTK
paint source for all 54 warm opens. The warm release-to-visible median was
213.9 ms for Clock and 190.1 ms for Dock. Across those two menus, median
matched RFB send-to-decode time was 3.4 and 1.5 ms.

The slowest warm Clock open took 355.8 ms. Its first draw came 201.0 ms
after the GTK popup returned. A 92.6 ms shelf export overlapped that
wait, and four main-thread samples from that export landed in libpng's
row encoder and zlib's deflate path. A 14.6 ms Clock icon redraw preceded
the export. The browser made the final popup artwork visible 2.7 ms after
decoding its last rectangle. The next two slowest Clock opens took 296.6
and 272.2 ms with larger GTK popup-call spans and no overlapping shelf
export. Encoding is one source of spikes.

A microbenchmark inside the same ARM64 guest compared Cairo's current PNG
export with GdkPixbuf compression levels. It encoded each of 56 analog Clock
surfaces seven times. All encoders produced identical decoded RGBA pixels.

| Encoder | Median CPU per surface | Worst surface median | Median PNG size | Largest PNG |
| --- | ---: | ---: | ---: | ---: |
| Cairo | 5.40 ms | 28.98 ms | 3,463 B | 14,445 B |
| GdkPixbuf level 0 | 2.42 ms | 12.72 ms | 9,360 B | 65,854 B |
| GdkPixbuf level 1 | 5.11 ms | 21.89 ms | 3,506 B | 15,185 B |
| GdkPixbuf level 3 | 5.26 ms | 17.50 ms | 3,406 B | 14,369 B |

The microbenchmark excludes frame transport and page decode. Compare
whole-frame latency and bytes in both browser paths before selecting an
encoder. The traced snapshot, probes, reports, and microbenchmark are in
`artifacts/live-checkpoint/docking-live-r50-menu-tail-research.tar` on Longitude.

### Exporting only the shelf icon selected by each frame

The first browser trial compared Cairo's normal PNG compression with
GdkPixbuf compression level zero in the same instrumented guest. A control
on the shelf's existing virtual socket invoked the real Clock tick with
seconds shown. Both Chrome and graphical Firefox used counterbalanced
blocks. There were 12 warm samples per browser, mode, and pointer position.
The benchmark timed the request in the browser through the Canvas paint
call and counted the complete shelf message as received.

With the pointer on the Clock, compression level zero cut median encode
and Base64 time from 23.2 to 12.9 ms in Chrome's guest and from 18.7 to
10.6 ms in Firefox's guest. Median frames grew from 12.2 to 28.3 KB in
both. Chrome's median request-to-paint fell from 187.1 to 158.7 ms with
p90 rising from 206.3 to 220.6 ms. Firefox's median rose from 110.2 to
125.9 ms with p90 falling from 209.6 to 149.0 ms. One Chrome baseline
frame was superseded before the tracked icon was observed in a paint.
These results keep the existing PNG compression.

The second browser trial used Cairo in both modes. The baseline encoded
and sent two PNGs in all 24 warm hovered updates, and each frame
referenced only one. The candidate registered the actual rendered surface
when producing a sprite or SVG reference. It emitted exactly one PNG in
23 of 24 updates. The remaining Firefox update emitted two PNGs and used
both. With the pointer outside the shelf both modes usually sent one.

| Warm hovered Clock measurement | Chrome baseline | Chrome selected icon | Firefox baseline | Firefox selected icon |
| --- | ---: | ---: | ---: | ---: |
| Median encode and Base64 | 23.3 ms | 8.9 ms | 18.7 ms | 9.3 ms |
| Median complete shelf message | 12.2 KB | 7.0 KB | 11.9 KB | 7.1 KB |
| Median request to shelf paint | 162.6 ms | 104.9 ms | 125.9 ms | 109.9 ms |
| p90 request to shelf paint | 220.4 ms | 187.5 ms | 145.3 ms | 127.4 ms |
| Maximum request to shelf paint | 237.3 ms | 254.3 ms | 159.7 ms | 193.4 ms |

Clock refresh still has a longer tail. This test times a controlled icon
update through shelf paint. Native menu popup latency has a separate path.
The comparison scripts, instrumented snapshots, and raw browser results
are in `artifacts/live-checkpoint/docking-live-r51-icon-export-research.tar`
on Longitude.

### Native menu position and grab-crossing queries on R51

A fresh Chrome trace collected six ten-open batches alternating Clock
and Dock. There were 27 warm opens per menu. The two-vCPU R51 guest's
pose table matched the packaged build byte for byte.

| Warm median | Clock | Dock |
| --- | ---: | ---: |
| Browser release to visible popup | 204.7 ms | 189.8 ms |
| GTK popup wall time | 62.6 ms | 59.6 ms |
| GTK popup return to first draw | 46.6 ms | 46.5 ms |
| First GTK draw to after-paint | 22.6 ms | 20.2 ms |
| After-paint to popup XDamage | 2.0 ms | 2.2 ms |
| After-paint to matching RFB send | 24.5 ms | 26.4 ms |
| RFB send to browser rectangle decode | 3.6 ms | 1.5 ms |

In the GTK version pinned by the preview, `gtk_menu_popup_at_pointer`
reads the pointer again, then calls `gtk_menu_popup_at_rect`. The
comparison supplied a one-pixel rectangle with the original release
event and GTK's usual gravity. One arm used the event window and its
local coordinates. A second used the root window and screen coordinates.
All three preserved the first menu rectangle in both run orders. The
event and root rectangle arms each removed one X11 pointer query from
every popup fully covered by the input trace. Some later samples
exceeded the native input trace capacity. Their visible-pixel timing
remains in the table, with native counts omitted.
[GTK pointer popup implementation](https://github.com/GNOME/gtk/blob/3.24.49/gtk/gtkmenu.c#L2262-L2301)

| Median release to visible | Pointer first, pointer | Pointer first, event rect | Pointer first, root rect | Root first, pointer | Root first, event rect | Root first, root rect |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clock | 225.8 ms | 190.6 ms | 219.9 ms | 204.9 ms | 211.7 ms | 197.6 ms |
| Dock | 211.9 ms | 213.6 ms | 187.4 ms | 175.0 ms | 182.6 ms | 217.5 ms |

Each cell has eight warm opens. The current preview keeps GTK's pointer
popup. The alternative medians varied with menu and run order.

A separate native-stack run captured six warm opens per menu and arm
with complete query coverage. All 12 baseline opens issued eight
pointer queries, and all 12 event-rectangle opens issued seven. The
removed call came from `gtk_menu_popup_at_pointer` and took 2.6 ms for
Clock and 3.5 ms for Dock at the median in this run. Six queries
came from GTK's synthetic pointer crossings when it takes the grab.
GTK queries both root and window coordinates for each of three
crossings. The remaining query came through PyGObject into
`gdk_device_get_position` while Docking checked whether a leave should
end hover. The synthetic crossings carry pointer coordinates already.
The GTK source and first-level GDK and GTK call offsets are recorded
in the stack report.
[GTK crossing implementation](https://github.com/GNOME/gtk/blob/3.24.49/gtk/gtkwidget.c#L11958-L11990)

The complete native-stack run measured 36.6 ms in XCB reply calls
for Clock and 34.2 ms for Dock during the GTK popup, at the median.
Those spans include the pointer queries. They overlap the native poll
intervals. The GTK thread spent 28.8 ms of CPU for Clock and 34.1 ms for
Dock in the same phase. After popup return, the first draw could still
be delayed. The slowest Clock open took 318.7 ms with 50.5 ms of shelf
export overlapping the 169.9 ms return-to-draw span. The slowest Dock
open took 336.5 ms and had no overlapping shelf export. In that sample
the GTK call, return-to-draw, and draw-to-after-paint stages took
109.4, 116.8, and 52.6 ms.

### TigerVNC frame pacing on R51

The guest could read the active FrameRate over the X11 VNC extension.
The attempted live change from 90 to 180 read back 90. The comparison
used separate snapshots with verified startup values and the same R51
application and pose table. Fresh Chrome sessions tested both visit
orders with seven warm samples per menu and rate.

| Warm median | 90 first, 90 FPS | 90 first, 180 FPS | 180 first, 90 FPS | 180 first, 180 FPS |
| --- | ---: | ---: | ---: | ---: |
| Clock after-paint to RFB send | 25.1 ms | 24.6 ms | 25.6 ms | 20.9 ms |
| Dock after-paint to RFB send | 25.6 ms | 26.8 ms | 28.5 ms | 22.7 ms |
| Clock release to visible | 204.3 ms | 240.2 ms | 217.6 ms | 210.9 ms |
| Dock release to visible | 248.9 ms | 189.3 ms | 202.9 ms | 188.3 ms |

The 180 FPS arms shortened Dock release-to-visible medians and
increased the slowest Clock opens in both orders. Typical RFB bytes
until the menu appeared were 17,555 for Clock and 17,560 for Dock
at both rates. The release uses 90 FPS. The pinned TigerVNC code
starts the frame timer at half an interval and schedules later ticks
at one full interval.
[TigerVNC frame timer](https://github.com/TigerVNC/tigervnc/blob/v1.15.0/common/rfb/VNCServerST.cxx#L718-L756)

### X11 requests blocking the GTK popup

A follow-up interposer recorded ARM64 caller stacks for
`xcb_wait_for_reply64` during the popup. It measured 11 warm opens
per menu in Chrome on the same R51 guest.

| Median XCB reply span per popup | Clock | Dock |
| --- | ---: | ---: |
| All recorded replies | 33.4 ms | 32.2 ms |
| XIGrabDevice | 17.9 ms | 15.8 ms |
| XIQueryPointer | 6.0 ms | 4.4 ms |
| XGetWindowProperty | 2.9 ms | 3.6 ms |
| XGetGeometry | 1.6 ms | 1.6 ms |
| XTranslateCoordinates | 1.4 ms | 1.8 ms |

The grab replies came from two GTK popup call sites. GTK first takes
the pointer and keyboard grabs on the transfer window and takes them
again on the visible menu. The browser drag-cursor shim passed each of
these calls through to libXi once. The per-API values are medians by
operation, so they need not add up to the median for a whole popup.
[GTK grab setup and final transfer](https://github.com/GNOME/gtk/blob/3.24.49/gtk/gtkmenu.c#L1775-L1892)

The raw traces, source, reports, and five diagnostic snapshots are in
`artifacts/live-checkpoint/docking-live-r52-native-menu-research.tar`
on Longitude. They use the existing R51 EROFS image.

### Earlier Xlib reply requests and menu geometry

The GDK seat grab takes and checks the pointer grab before it requests
the keyboard grab. A keyboard failure releases the pointer. An
instrumented experiment kept those requests and checks in order. It
prefetched the grab reply after Xlib had sent both the grab and
earlier requests. Xlib still consumed each result in its original
order. All 32 warm trial opens prefetched and consumed exactly
four grab replies per popup. No prefetched replies were left over.
[GDK seat grab](https://github.com/GNOME/gtk/blob/3.24.49/gdk/gdkseatdefault.c#L126-L164),
[Xlib reply processing](https://github.com/mirror/libX11/blob/master/src/xcb_io.c#L621-L697)

| Warm Chrome median | Stock first, stock | Stock first, prefetch | Prefetch first, stock | Prefetch first, prefetch |
| --- | ---: | ---: | ---: | ---: |
| Clock release to visible | 226.3 ms | 196.5 ms | 236.8 ms | 216.2 ms |
| Dock release to visible | 233.6 ms | 206.2 ms | 207.7 ms | 189.8 ms |
| Clock GTK popup wall time | 68.2 ms | 62.9 ms | 68.7 ms | 61.9 ms |
| Dock GTK popup wall time | 88.1 ms | 70.7 ms | 64.3 ms | 58.2 ms |

The largest samples varied. The rounded Clock maxima were 272 and
288 ms when stock ran first, and 356 and 298 ms in the reverse order.
The Dock maxima were 294 and 274 ms when stock ran first, and 272 and
319 ms in the reverse order. There were eight warm opens per menu and
arm. The separate clean comparison determines how much of the median
improvement transfers to a packaged guest.

Another trial selected the only active monitor during the GTK menu
popup. All covered stock lookups agreed with the shortcut. The two
run orders used nine warm opens per menu and arm. Clock medians were
220.8 versus 219.5 ms and 211.2 versus 216.8 ms. Dock medians were
213.9 versus 221.2 ms and 202.8 versus 187.3 ms. The active release
uses GTK's usual monitor lookup. [GDK monitor selection](https://github.com/GNOME/gtk/blob/3.24.49/gdk/gdkdisplay.c#L2534-L2581)

A third trial reused coordinates supplied by the synchronous GTK
grab-crossing event. In all 32 warm control opens, the drawing-area
frame test agreed with Docking's live pointer query. Eight warm opens
per menu and arm gave Clock medians of 350.2 versus 204.9 ms with the
control first and 211.6 versus 241.8 ms with the event first. The Dock
medians were 251.1 versus 189.4 ms with the control first and 216.5
versus 204.9 ms with the event first. The Clock result reversed with
order. The current preview uses its normal hover check.

### Clean packaged reply-prefetch comparison

The R53 trial uses the existing GTK menu and enables the reply prefetch
during its context menu call. Four fresh Chrome guests compared the
compiled candidate with R51 in both orders. Each cell has ten warm opens.

| Warm release to visible | R51 first, R51 | R51 first, R53 | R53 first, R51 | R53 first, R53 |
| --- | ---: | ---: | ---: | ---: |
| Clock median | 204.9 ms | 235.8 ms | 226.2 ms | 202.1 ms |
| Clock p90 | 246.6 ms | 290.4 ms | 331.0 ms | 236.4 ms |
| Dock median | 188.5 ms | 191.7 ms | 216.2 ms | 185.3 ms |
| Dock p90 | 255.6 ms | 219.3 ms | 256.0 ms | 212.1 ms |

The clean Clock result reversed with visit order. The first VNC
rectangle covering the menu was about 30 ms later in the first
candidate visit and 27 ms earlier in the reverse visit. The Dock's
p90 improved by 36 and 44 ms. R51 remains the website preview.

Both packages passed the Chrome native menu actions, including
keyboard submenu navigation, Escape, outside dismissal, the Clock
toggle and adding native menu items. The second client in the XInput2
test also reported a successful keyboard grab while the holder was
running. Both builds reported the same outcome. The fixture leaves
the keyboard-denial rollback case unverified. The candidate passed
19 static website tests and matched R51's hover pose table byte for byte.

The clean candidate, source patch, native actions, and three
instrumented comparisons are in
`artifacts/live-checkpoint/docking-live-r53-grab-research.tar`
on Longitude.

### Dock-only prefetch under alternating menus

A second clean snapshot enabled reply prefetch for the Dock context
menu. Both menus ran in the same guest, alternating after each
dismissal. Each result has 11 warm samples per menu and arm.
The Dock-only snapshot reused the R53 disk and matched R51's hover
pose table exactly.

| Warm release to visible | R51 first, R51 | R51 first, Dock-only | Dock-only first, R51 | Dock-only first, Dock-only |
| --- | ---: | ---: | ---: | ---: |
| Dock median | 189.8 ms | 205.8 ms | 204.4 ms | 203.3 ms |
| Dock p90 | 270.4 ms | 211.3 ms | 242.1 ms | 222.8 ms |
| Dock maximum | 287.8 ms | 273.4 ms | 252.6 ms | 281.5 ms |
| Clock median | 190.1 ms | 221.4 ms | 236.3 ms | 221.3 ms |
| Clock p90 | 309.4 ms | 237.7 ms | 311.9 ms | 329.5 ms |

The Dock p90 improved by 59 and 19 ms. Its median rose by 16 ms
when R51 ran first. The Clock served as a control inside the mixed
workload and varied with visit order. The local preview serves R51.
The mixed trial's source diff, snapshot, and logs are in
`artifacts/live-checkpoint/docking-live-r53-dock-only-research.tar`
on Longitude.

### Clock refreshes competing with the first native menu paint on R54

The accelerated R54 guest ran the same default analog Clock render in every
refresh arm. The test queued the real periodic callback immediately after GTK
returned from its popup call and reset the remembered minute for that tick.
The Clock kept its normal preference for hiding seconds. Both Chrome and
graphical Firefox measured right-button release through the first browser
frame with the expected native menu pixels. Each browser ran the four arms
in both orders with seven warm opens per menu and arm in each order.

| Browser and menu | Immediate refresh median, orders 1 / 2 | Idle refresh median | Refresh after GTK paint median | No injected refresh median |
| --- | ---: | ---: | ---: | ---: |
| Chrome Clock | 286.5 / 240.0 ms | 171.1 / 204.3 ms | 184.9 / 220.4 ms | 188.9 / 256.2 ms |
| Chrome Dock | 287.9 / 273.5 ms | 199.9 / 190.0 ms | 189.6 / 222.8 ms | 197.8 / 198.0 ms |
| Firefox Clock | 326.2 / 312.1 ms | 213.4 / 240.8 ms | 219.8 / 224.0 ms | 243.8 / 242.4 ms |
| Firefox Dock | 325.9 / 290.4 ms | 228.0 / 243.9 ms | 208.3 / 198.8 ms | 226.3 / 224.9 ms |

All 56 warm immediate refreshes rendered the Clock before GTK finished
painting the menu. Shelf work accounted for 35.7–51.3 ms of the median
GTK wait across the eight menu, browser, and order groups. All 56 idle
refreshes and all 56 explicit after-paint refreshes rendered once the
menu had painted. The hard gate always released on the GTK signal in
these runs. Lower priority removed the controlled overlap in both browsers
without coordinating the Clock applet with individual popup widgets.
An idle source runs when no higher-priority event is pending, so the
outcome depends on the paint event already being ready.
[GLib idle scheduling](https://docs.gtk.org/glib/func.idle_add_full.html),
[GDK redraw priority](https://docs.gtk.org/gdk3/const.PRIORITY_REDRAW.html),
[GDK frame completion](https://docs.gtk.org/gdk3/signal.FrameClock.after-paint.html)

The release-to-visible gain for the idle arm ranged from 35.7 to 115.4 ms
at the median under this deliberate overlap. Its worst Firefox Dock open
in the reverse order was 341.0 ms versus 326.7 ms with immediate refresh.
The quiet arm still has substantial first-menu-paint latency. These
measurements do not estimate how often a refresh coincides with ordinary
visits, and they are separate from a clean packaged candidate.

The exact snapshot, source, and raw records are in
`artifacts/live-checkpoint/docking-live-r55-clock-overlap-research.tar`
on Longitude. It uses the R54 EROFS and existing R54 website output.

### Queuing routine Clock presentation at idle in R55

R55 keeps the existing timer and alarm check. A routine refresh queues one
idle callback for icon and tooltip presentation. Multiple ticks share a
pending callback, which is cancelled when the applet stops or the alarm
needs immediate presentation. The change is in the accelerated website
guest installer. It reuses the R54 EROFS and reduced-motion snapshot. The
exported native pose table is identical.

The follow-up trace invoked the same default-minute callback at normal
priority in both arms. One arm let the production code queue its idle
callback. The control called `present()` in the timer callback. Chrome
recorded seven warm opens per menu, arm, and order. Firefox recorded six.

| Browser and menu | Immediate median, orders 1 / 2 | R55 median, orders 1 / 2 | GTK return to after-paint, immediate → R55 |
| --- | ---: | ---: | ---: |
| Chrome Clock | 287.5 / 251.6 ms | 204.7 / 252.7 ms | 147.4 → 62.7 / 135.8 → 67.3 ms |
| Chrome Dock | 272.5 / 252.9 ms | 206.8 / 205.5 ms | 155.3 → 67.5 / 138.1 → 68.2 ms |
| Firefox Clock | 354.7 / 286.9 ms | 216.3 / 284.1 ms | 167.2 → 80.2 / 152.3 → 104.1 ms |
| Firefox Dock | 310.8 / 282.0 ms | 233.2 / 236.6 ms | 168.5 → 76.5 / 145.4 → 87.6 ms |

Clock rendering moved past the first native menu paint in all 52 warm
production samples. Release-to-visible medians fell in seven of eight
comparisons. The remaining Chrome Clock median was effectively flat.
In that order, its median release-to-XInput time rose from 16.4 to 40.0 ms
and its median GTK handler span rose from 60.9 to 83.1 ms. The corresponding
Dock release-to-XInput time stayed near 2 ms in both arms. The XInput
marker is the GTK process reading the native event. It includes earlier
browser, virtual socket, VNC, and X11 work. These results leave the
source of that earlier delay open.

The clean build passed 19 website tests, Chrome's accelerated and
reduced-motion interaction checks, and graphical Firefox's native Clock
menu, Calendar, folder, screenshot, and GIF checks. The diagnostic capture
also exercised duplicate-tick coalescing, alarm presentation, and applet
stop against the installed ARM64 guest code. The packaged overlay, motion
snapshot, traces, and raw browser results are in
`artifacts/live-checkpoint/docking-live-r55-handoff.tar` on Longitude.

### Following the release packet into TigerVNC and X11 on R55

A separate diagnostic snapshot kept R55's two-CPU guest and identical
hover geometry. The browser recorded outbound RFB byte offsets and the
promise for each stream write. An ARM64 interposer logged the actual
TigerVNC `recv()` offset and prefix. All 1,692 observed receive prefixes
matched the corresponding browser byte offsets. The release coordinates
and XInput timestamp identified the same native right-button event in
every sample. Chrome recorded 15 warm Clock and Dock opens per order.
Graphical Firefox recorded 12. Each browser ran both orders in fresh
restores. The captured four runs contain 108 matched warm samples.
[TigerVNC socket input](https://github.com/TigerVNC/tigervnc/blob/v1.15.0/common/rdr/FdInStream.cxx),
[TigerVNC RFB pointer parser](https://github.com/TigerVNC/tigervnc/blob/v1.15.0/common/rfb/SMsgReader.cxx#L273-L302)

| Browser and menu | Median browser send to TigerVNC receive, orders 1 / 2 | Median X11 event timestamp to Docking's XInput read | Release to visible median |
| --- | ---: | ---: | ---: |
| Chrome Clock | 3.1 / 0.6 ms | 21.4 / 4.5 ms | 366.1 / 220.1 ms |
| Chrome Dock | 0.8 / 0.7 ms | 2.2 / 2.7 ms | 285.1 / 288.8 ms |
| Firefox Clock | 1.2 / 2.5 ms | 3.0 / 2.5 ms | 241.7 / 234.5 ms |
| Firefox Dock | 0.9 / 1.0 ms | 2.2 / 2.7 ms | 243.0 / 253.1 ms |

The longest browser-send-to-receive interval was 19.8 ms. The slowest
warm Chrome Clock click took 563.2 ms, with 10.6 ms to TigerVNC receive,
3.8 ms from receive to the X11 event timestamp, and 211.5 ms from that
stamp to Docking reading the event. Recorded XCB waits covered 15.6 ms
of the latter interval. The profiled right-button press callback ran
near its end. Other delayed Clock releases overlapped ongoing shelf
paints. A separate 838.1 ms Dock outlier reached the XInput reader in
2.8 ms, then spent 474.0 ms in the menu handler and 197.3 ms from the
first draw to GTK after-paint. Several stages can contribute spikes.
The comparison uses an instrumented guest, and its end-to-end timings
vary by run. Cross-clock uncertainty is material near 1 ms. The two
X11 timestamps are from the same guest.

The first uncorrected reverse run reached a real 184 × 160 Dock menu
that fell below the browser's earlier pixel threshold. The quoted runs
use the corrected threshold in both orders and both browsers. The
snapshot, sources, and matched traces are in
`artifacts/live-checkpoint/docking-live-r56-menu-wire-research.tar`
on Longitude. Run them with the existing R55 guest image and website.

### Native delivery after an X11 socket write on R55

A second snapshot recorded the X server's `writev` and `sendmsg` calls
for button events and captured XCB caller stacks throughout the click.
All 136 right-button releases matched the server's wire event timestamp
and Docking's XInput lookup. The native timestamps use the same guest
clock. The recipient can read while the sender is still returning, so
individual write-end to read intervals can be slightly negative. The
report retains both sides of the write call.

A pointer sweep moved across the shelf and clicked as soon as it reached
the target. The stationary arm clicked the same coordinates without the
sweep. Each Chrome order measured eight warm clicks per menu and arm.

| Time from X11 event timestamp to XInput lookup | Stationary median | Sweep median | Sweep maximum |
| --- | ---: | ---: | ---: |
| Clock, stationary first | 2.1 ms | 26.1 ms | 59.7 ms |
| Clock, sweep first | 9.3 ms | 10.4 ms | 61.5 ms |
| Dock, stationary first | 2.4 ms | 6.6 ms | 15.4 ms |
| Dock, sweep first | 2.9 ms | 17.2 ms | 75.5 ms |

The slowest Clock and Dock sweep samples entered the X11 socket write
within 2.0 and 1.0 ms of the event timestamp, then waited 59.4 and
74.5 ms before the XInput lookup. Some long waits overlapped shelf
painting. Others included GTK monitor and popup geometry queries
and synchronous window reconfiguration. Measured XCB replies covered
14–31 ms in several of these waits and zero in others. The write trace
locates the wait after X11 output. It does not distinguish an event
already in Xlib's queue from one still waiting for a client socket read.

A separate comparison held button 3 for 40 or 135 ms. A longer hold
usually left the press callback complete by release. Clock release-to-
visible medians improved in one run order and rose in the reverse order.
The preview keeps ordinary browser button timing.

The standalone snapshot, symbolizer, and raw traces are in
`artifacts/live-checkpoint/docking-live-r56-native-release-research.tar`
on Longitude. It uses the R55 guest image. Re-symbolize against the
same native library build recorded in `r43-build-path`.

### Delaying tooltip creation after pointer motion

A same-guest Chrome comparison waited 72 ms before showing a newly
requested tooltip, with a normal GLib idle source as the control. Both
arms swept across the shelf and immediately clicked. Eight warm opens
per menu and arm were measured in each counterbalanced order.

| Release to visible median | Stock first, stock → dwell | Dwell first, stock → dwell |
| --- | ---: | ---: |
| Clock | 271.2 → 244.7 ms | 222.8 → 210.3 ms |
| Dock | 246.8 → 222.9 ms | 228.4 → 213.0 ms |

The longest Clock input read wait grew from 84.4 to 100.5 ms in the
first order and from 66.2 to 122.5 ms in the reverse order. The
instrumented tooltip calls still occurred in the dwell arm. In four
first-order collisions, a delayed show began 72.7–76.2 ms after its
request. The worst reverse-order click began building the tip after GTK
had completed the button press and after X11 had emitted its release.
The tooltip call overlapped 85.3 ms of its release-to-input span. This
identifies a native tooltip build that can be avoided during a real
right-button press. It also identifies remaining input queue time that
shifting a timer alone does not solve.

The original tooltip schedule remains in R55. The trace snapshot and
measurements are in
`artifacts/live-checkpoint/docking-live-r56-tooltip-dwell-research.tar`
on Longitude. It uses the R55 guest image and native release trace tools.

### Deferring new tooltip work while the context button is held

The research guest reused Docking's existing accelerated input state to
skip pending tooltip construction while button 3 was held. Both browsers
swept across the shelf and then clicked. Both orders used seven warm
opens per menu and arm. Chrome also tested a combined dwell and button
check. The table compares the button check alone with stock R55.

| Browser and menu | Release to visible median, stock → check in orders 1 / 2 | Maximum X11 timestamp to XInput lookup, stock → check |
| --- | ---: | ---: |
| Chrome Clock | 286.9 → 200.8 / 254.6 → 233.5 ms | 86.4 → 15.4 / 64.4 → 44.9 ms |
| Chrome Dock | 267.9 → 211.5 / 222.8 → 238.1 ms | 89.5 → 14.1 / 16.4 → 27.8 ms |
| Firefox Clock | 312.6 → 239.1 / 282.1 → 300.2 ms | 117.0 → 24.8 / 116.8 → 52.0 ms |
| Firefox Dock | 289.7 → 282.8 / 270.9 → 333.0 ms | 97.3 → 34.6 / 72.8 → 68.8 ms |

The Clock trace recorded 13 overlapping tooltip builds in stock and
zero with the button check across the 28 warm opens per arm. It marked
10 skipped calls near release under the new check. The Clock's slowest
native input reads improved in all four runs. Browser-visible Clock
latency reversed in one Firefox order, and the Dock timing varied. The
combined dwell arm added a slow tail in the reverse Chrome order.
The standalone diagnostic guest continues to render normal tooltip calls.

For the two slowest clicks in each menu, browser, and order group from
[the prior packet trace](#following-the-release-packet-into-tigervnc-and-x11-on-r55),
the largest excess over the corresponding stage median was in GTK's menu
handler in six cases and between its return and first paint in seven.
Input delivery accounted for one of those 16 cases, and the final visible
update accounted for two. Shelf-triggered input delays are one contributor
to the tail.

The diagnostic snapshot, case reports, and stage source are in
`artifacts/live-checkpoint/docking-live-r57-tooltip-press-research.tar`
on Longitude. It uses the R55 guest image and the R56 native release
trace library. A separate clean package determines release behavior.

### Clean R57 tooltip guard in Chrome and Firefox

Four fresh guests per browser compared the packaged R55 and R57 builds
in both orders. The actual pointer swept across the shelf and then clicked
at the same menu anchor. The browser observed the button release and
visible popup pixels. The guest ran without the diagnostic hooks. Each
Chrome cell has ten warm opens and each Firefox cell has nine.

| Browser and menu | Median, R55 → R57 in orders 1 / 2 | p90, R55 → R57 in orders 1 / 2 |
| --- | ---: | ---: |
| Chrome Clock | 273.3 → 236.0 / 239.8 → 216.9 ms | 322.2 → 264.8 / 297.3 → 321.1 ms |
| Chrome Dock | 285.0 → 246.1 / 261.6 → 229.6 ms | 353.6 → 287.4 / 336.6 → 300.1 ms |
| Firefox Clock | 317.9 → 254.1 / 300.0 → 249.1 ms | 366.9 → 361.1 / 357.3 → 344.4 ms |
| Firefox Dock | 282.6 → 310.7 / 363.3 → 323.1 ms | 390.1 → 375.9 / 564.6 → 382.8 ms |

The Clock median fell by 23–64 ms across all four comparisons. Its
largest sample also fell in each comparison. Chrome's second Clock p90
rose. Dock medians improved in three comparisons, and the Firefox median
rose by 28 ms when R55 ran first. These are short swept-pointer runs and
describe the workload that triggered the tooltip interference.

The clean package passed 19 website checks, both Chrome display modes,
and graphical Firefox. Chrome verified that a real tooltip shows on
hover, hides for the Clock context menu, and shows again after dismissal.
The live checks also covered pin order, Calendar, the folder and saved
screenshot, and the switch back to GIF. The release patch, snapshot, and
clean browser evidence are in
`artifacts/live-checkpoint/docking-live-r57-handoff.tar` on Longitude.

### Bounded X11 event dispatch while the native menu maps

The isolated R58 guest used the R55 disk and the R55 motion overlay.
It called the same GDK source dispatch up to four times within one
GLib callback after the real native popup returned and before its
first completed paint. The stock source delivers one event per callback.
The trial kept GDK's event order, reused its prepare check, and limited
extra work to the menu scope. Every one of the 64 warm trial opens
recorded 15 extra dispatches. All traced first-paint sources came from
the same native menu MapNotify.
[GDK X11 event source](https://raw.githubusercontent.com/GNOME/gtk/3.24.49/gdk/x11/gdkeventsource.c),
[GLib source function API](https://docs.gtk.org/glib/method.Source.set_funcs.html)

| Browser and menu | Median popup return to first GTK draw, stock → batch in orders 1 / 2 | Median release to visible |
| --- | ---: | ---: |
| Chrome Clock | 50.3 → 44.4 / 42.7 → 51.4 ms | 231.0 → 219.5 / 189.3 → 200.4 ms |
| Chrome Dock | 54.8 → 45.7 / 50.8 → 42.3 ms | 213.7 → 189.8 / 192.8 → 203.9 ms |
| Firefox Clock | 63.2 → 50.5 / 54.0 → 65.4 ms | 284.1 → 267.3 / 210.1 → 257.9 ms |
| Firefox Dock | 66.1 → 54.4 / 59.5 → 72.0 ms | 227.3 → 246.5 / 209.2 → 250.7 ms |

Chrome recorded nine warm opens per menu, order and arm. Graphical
Firefox recorded seven. Native draw timing improved by 8.5–11.7 ms for
Dock in three comparisons, then rose by 12.5 ms in the reverse Firefox
order. Browser-visible results varied across the four orders. R57 uses
the standard GDK event source. The trial archive is
`artifacts/live-checkpoint/docking-live-r58-gdk-menu-batch-research.tar`
on Longitude.

### Following MapNotify from the X server to GTK paint on R57

The R59 capture used the released R57 overlay and EROFS. Its diagnostics
recorded the server's write, the Xlib client's socket receive, GDK's
`XNextEvent`, and the source that scheduled the same menu's paint. The
window and wire sequence matched through all four markers in each of the
64 warm Chrome opens. The two orders compared stock dispatch and the
bounded batch from R58 with eight warm samples per menu and arm.

| Stock median | Clock, stock first / reverse | Dock, stock first / reverse |
| --- | ---: | ---: |
| X server write before the popup call returns | 30.5 / 27.9 ms | 29.5 / 27.6 ms |
| Server write start to client receive | 1.0 / 0.4 ms | 0.5 / 0.1 ms |
| Client receive to GDK taking the event | 71.7 / 57.5 ms | 67.9 / 65.3 ms |
| GDK taking the event to creating its paint source | 0.4 / 0.3 ms | 0.5 / 0.3 ms |
| Paint source to before-paint | 9.9 / 7.2 ms | 8.5 / 9.5 ms |

The slowest observed stock client-queue wait was 132.4 ms. The event
was usually read from the socket while GTK was still inside its popup
call. Other X11 events preceded it in the client queue. Stock opens
read about 20–21 raw X11 events for Clock and 30 for Dock between the
popup return and the paint-triggering MapNotify, inclusive. About 5–6
were property notifications for Clock and 16 for Dock. Dock still used
a fresh native grab transfer window. Batching left those counts broadly
unchanged and its gain reversed with order in the Clock samples.

The raw output, exact native sources and snapshot are in
`artifacts/live-checkpoint/docking-live-r59-menu-map-wire-research.tar`
on Longitude. It reuses the R58 dispatch probe and the R57 image.

### Reusing the offscreen transfer window for Dock on R57

This trial extended the already packaged Clock reuse mechanism to the
Dock menu with the same GDK shim. It preserved the real GTK popup,
keyboard and pointer grabs, and normal Escape dismissal. The GDK trace
saw a different auxiliary XID for every warm stock Dock open, and the
same reusable window for every candidate Dock open. It also saw the
usual Clock reuse in both arms. Dock's median raw event count before
its first paint source fell from 30 to 20 in every order and browser.
Property notifications for the auxiliary window fell from 13 to two.

| Dock measurement | Chrome stock first | Chrome reuse first | Firefox stock first | Firefox reuse first |
| --- | ---: | ---: | ---: | ---: |
| Stock menu median | 196.4 ms | 197.9 ms | 275.2 ms | 247.3 ms |
| Reuse menu median | 227.2 ms | 214.7 ms | 222.9 ms | 258.6 ms |
| Stock slowest sample | 338.9 ms | 329.8 ms | 375.0 ms | 303.6 ms |
| Reuse slowest sample | 294.0 ms | 262.4 ms | 294.5 ms | 377.3 ms |
| Stock popup return to first draw median | 53.1 ms | 53.7 ms | 76.5 ms | 66.2 ms |
| Reuse popup return to first draw median | 50.4 ms | 51.4 ms | 57.3 ms | 72.8 ms |

Chrome recorded eight warm opens and Firefox seven for each menu, order,
and arm. The Clock control varied across the same visits, including a
50 ms median drop in Firefox when stock ran first and a 53 ms increase
in the opposite order. Fewer events did not establish a repeatable
visible gain. R57 keeps the existing Clock-only reuse scope. The exact
snapshot and all traces are in
`artifacts/live-checkpoint/docking-live-r60-dock-transfer-research.tar`
on Longitude.

## Finding the callbacks ahead of native menu paint on R57

The two-vCPU R57 guest was restored from the same EROFS and repackaged
with timing only around GTK's real popup and draw callbacks. Two Chrome
run orders alternated these timestamps alone with timestamps plus
a thread CPU sampler and Python 3.13 stack trampolines. All 72 browser
opens were matched to native GTK draws. The first open of each variant
and menu was excluded from the warm summaries.

With sampling off, the Clock waited 43–44 ms from GTK popup return to
first draw across the two run orders, of which 40–41 ms was on
Docking's main-thread CPU. The Dock menu waited 47–60 ms with 44–57 ms
of CPU. The sampled runs resolved XCB reply reads in
`Coverage.refresh` and `Coverage.tree`, and the native work-area
tracker's Python event filter during that interval. Native menu drawing
itself took another 21–37 ms at the median. The profile attributes
competing work and the timestamps quantify the stage. Sample proportions
are sensitive to when the guest delivers signals and the sampled run
has occasional longer tails.

In the older R59 profile most clock samples had a PC at libc
`clock_gettime+0x44`, the instruction immediately after the ARM64
`svc` in this guest. A separate benchmark ran seven batches of
40,000 reads on the shipped R57 guest. The guest reported no vDSO.
The median per call was 548 ns of thread CPU through libc and 412 ns
through the direct syscall. The virtual counter was readable at 194 ns
at the median. These timings measure individual calls and explain why
the sampled clock location alone was weak evidence of a large clock cost.

The replay inputs, raw data, reports, and diagnostic snapshot are in
`artifacts/live-checkpoint/docking-live-r61-menu-cpu-research.tar` on
Longitude. Extract to `artifacts/live-work/popup-position`, restore the
R57 stage from the handoff, and use `run-r61-menu-cpu-profile.sh` for
the paired capture and browser runs. The symbol reporter takes the
extracted R57-compatible guest filesystem as its first argument.

## Yielding X11 coverage scans to native menu paint

The accelerated preview receives a shelf coverage mask from the X11
compositor with the desktop frame. The fallback XCB coverage tracker
still needs its own state to route hover. A window-stack change made it
scan the root tree and wait synchronously for window attributes on the
GTK main thread, including when a menu was ready to draw.

When the compositor supplies the browser mask, R62 marks the tracker
stale immediately and queues one idle refresh. GTK can draw in the
meantime, and the stale state prevents direct hover routing across a
possibly newly covered area. On loss of the compositor mask, the
fallback still refreshes synchronously before acknowledging the
browser's request. The existing drag deferral shares the idle refresh.

The two-variant research guest kept R57's image, native pose table, and
two-vCPU configuration. Each browser ran both visit orders with eight
warm repeats per menu and variant. The first draw is a native GTK
timestamp. The visible result starts at the RFB button release and ends
when the real menu changes the expected region of the browser canvas.

| Browser and visit order | Menu | Popup return → GTK draw, median ms | RFB release → visible menu, median ms |
| --- | --- | ---: | ---: |
| Chrome, synchronous first | Clock | 51.5 → 26.1 | 271.0 → 193.5 |
| Chrome, synchronous first | Dock | 44.7 → 28.3 | 207.1 → 164.4 |
| Chrome, idle first | Clock | 46.9 → 28.9 | 223.8 → 203.0 |
| Chrome, idle first | Dock | 47.9 → 31.2 | 194.1 → 182.7 |
| Firefox, synchronous first | Clock | 52.0 → 29.2 | 245.7 → 209.3 |
| Firefox, synchronous first | Dock | 56.8 → 44.1 | 216.6 → 214.7 |
| Firefox, idle first | Clock | 46.8 → 41.8 | 192.2 → 222.4 |
| Firefox, idle first | Dock | 55.3 → 36.0 | 232.4 → 227.5 |

The native wait improved in all eight comparisons. Seven visible
medians improved, and one Firefox Clock comparison was 30 ms slower.
The GTK popup call and browser transport still contribute to the full
delay. The research snapshot, paired measurements, scheduling tests,
and build drivers are in
`artifacts/live-checkpoint/docking-live-r62-coverage-idle-research.tar`
on Longitude.

## Filtering irrelevant work-area events before Python

R63 uses the R62 guest and adds a C filter in front of Docking's
existing X11 work-area callback. The filter accepts structural changes,
the root's work-area and client-list properties, and window strut
properties. Python still decides which clients affect Docking and
schedules the refresh. A predicate check verifies root and foreign
properties, structural events, and unrelated pointer motion.

In the candidate arm Python received 377/1,148 and 383/1,212 events
in Chrome, and 377/1,148 and 376/1,198 in Firefox. The two orders had
eight warm samples per menu and variant. Sorting the events before
Python saved 3–24 ms from GTK popup return to first draw in seven
comparisons. The eighth, Firefox Clock with the candidate first, added
0.6 ms. Release-to-visible medians varied more than the native stage.

| Browser and visit order | Clock median visible, ms | Dock median visible, ms |
| --- | ---: | ---: |
| Chrome, Python first | 188.0 → 182.7 | 173.4 → 156.7 |
| Chrome, prefilter first | 195.9 → 187.3 | 180.4 → 197.3 |
| Firefox, Python first | 220.1 → 205.4 | 225.5 → 215.0 |
| Firefox, prefilter first | 188.1 → 218.4 | 208.7 → 210.7 |

The production preview stays on R62. The R63 ARM64 source, predicate
check, snapshots, and paired traces are in
`artifacts/live-checkpoint/docking-live-r63-workarea-filter-research.tar`
on Longitude. The next unmeasured possibility inside the popup call
is to use the same XIQueryPointer reply for the root and window
coordinates of each native synthetic crossing. GTK currently calls
both GDK position methods for each crossing. The saved R52 stacks
tie those calls to six XIQueryPointer requests per menu open. The
two coordinates would need to come from the same successful reply
with the equivalent device, screen, and scaling. [GTK crossing implementation](https://raw.githubusercontent.com/GNOME/gtk/3.24.49/gtk/gtkwidget.c#L11958-L11990)

## Reading both GTK crossing coordinates in one XI2 request

The R64 trial used the two-vCPU R62 guest. In this pinned GTK build a
synthetic crossing reads the root coordinates and then the local
coordinates for the same device. An XI2 reply for the window includes
both. The trial used that reply for the two coordinates and kept GTK's
local-coordinate conversion. The exact Gtk and Gdk binaries and three
call sites were checked. An unmatched reply uses the normal root query.
[GTK crossing source](https://raw.githubusercontent.com/GNOME/gtk/3.24.49/gtk/gtkwidget.c#L11958-L11990),
[GDK's XI2 reply and scaling](https://raw.githubusercontent.com/GNOME/gtk/3.24.49/gdk/x11/gdkdevice-xi2.c#L323-L375)

Across Chrome and Firefox, all stationary control opens used eight
XI2 pointer queries and all candidate opens used five. The control
root coordinates agreed with the subsequent window reply in every
stationary crossing. Both modes produced the same native menu
rectangle for Clock and Dock. A separate Chrome sweep with the pointer
moving after release recorded one coordinate difference between the
two control queries. The paired mode supplies both coordinates from
the same instant. No candidate open needed the fallback.

| Browser and visit order | Clock visible median, ms | Dock visible median, ms |
| --- | ---: | ---: |
| Chrome, stock first | 214.2 → 185.5 | 173.3 → 164.2 |
| Chrome, paired first | 190.1 → 212.7 | 178.3 → 195.0 |
| Firefox, stock first | 207.1 → 210.9 | 196.6 → 201.8 |
| Firefox, paired first | 216.6 → 223.9 | 277.2 → 218.2 |

The native popup call shortened in seven of the eight paired
comparisons. Three browser-visible medians improved. The paired-query
helper stays in research. The native code, raw results, browser
drivers, and research snapshot are in
`artifacts/live-checkpoint/docking-live-r64-crossing-reply-research.tar`
on Longitude. Extract to `artifacts/live-work/popup-position` and use
the R62 stage and R61 sampler dependency.

## Keeping hover on the current pointer when a guest frame arrives late

A headed Chrome baseline alternated x ≈ 300 and x ≈ 340 near the shelf
bottom after R62 was ready. The browser began submitting a changed
Firefox-icon transform after 1.6 ms at the median. Some subsequent
guest frames made the icon travel back toward its old location despite
a steady pointer. On the same 16-step audit in graphical Firefox, 12
steps did not reach the target within 330 ms. The observation records
Canvas submission and animation callbacks, so it excludes display
scanout time.

The guest already sends the actual shelf slice and item-geometry
validation for local drag. These are often valid while it is still
animating toward a pointer update. R65 uses the same slice to keep
drawing the current native hover target. The new path requires the
pointer inside the current guest input region and the exported native
target, the same pose-table dimensions, and current window coverage.
The established path still uses an exact matching native pose when
one is available.

| Browser and visit order | R62 steps that reached and held target | R65 steps that reached and held target | R62 backward movements over 1 px | R65 backward movements over 1 px |
| --- | ---: | ---: | ---: | ---: |
| Chrome, R62 first | 11/16 | 16/16 | 14 | 0 |
| Chrome, R65 first | 16/16 | 16/16 | 0 | 0 |
| Firefox, R62 first | 9/16 | 16/16 | 8 | 0 |
| Firefox, R65 first | 15/16 | 16/16 | 2 | 0 |

Each step measured the submitted icon transforms until the next
pointer input or 330 ms. The candidate used the extra geometry on
30 frames in the first Chrome order and six in the reverse Firefox
order. The other two orders did not exercise the extra path.
The reproduction is
`artifacts/live-checkpoint/docking-live-r65-hover-geometry-research.tar`
on Longitude. It includes the individual paint observations and the
baseline and candidate drivers. R65 uses the exact R62 guest.

## Letting the Dock menu paint before exporting another shelf frame

The R66 experiment used the two-vCPU guest and the R65 browser shelf.
It recorded every browser shelf publication between the GTK popup
call and the menu's first completed draw. Each browser tested both
visit orders, with eight warm stationary and swept repeats per menu
and variant. A swept repeat moved across the shelf and opened the
native menu as soon as it reached the target.

Every one of the 32 swept Dock-menu control opens ran two shelf
exports after the GTK popup call returned. Together the exports took
40–86 ms. The candidate deferred both exports in 31 of its 32
swept opens and queued one shelf redraw after GTK's first draw.
The hold ended on a menu draw, hide, or a 160 ms timeout.

| Browser and visit order | Popup return → GTK first draw, median ms | RFB release → visible Dock menu, median ms |
| --- | ---: | ---: |
| Chrome, standard first | 91.5 → 36.5 | 269.9 → 240.8 |
| Chrome, deferral first | 83.8 → 37.2 | 273.1 → 207.2 |
| Firefox, standard first | 113.3 → 52.1 | 398.2 → 293.3 |
| Firefox, deferral first | 109.9 → 48.2 | 349.0 → 309.3 |

Exports rarely overlapped stationary opens. The Clock menu only
encountered this overlap in a minority of swept opens, and its
browser-visible result depended on order. The evidence supports
scoping the change to the native Dock background menu.

The research snapshot, sources, raw browser results, and classifiers are
in `artifacts/live-checkpoint/docking-live-r66-menu-shelf-research.tar`
on Longitude. Extract into `artifacts/live-work/popup-position` and run
the Chrome and Firefox drivers with the R65 stage.

### Clean R67 release comparison

The clean builds used the same guest disk and browser hover code.
Only R67's accelerated guest defers shelf exports for the background
menu. Chrome measured eight warm swept opens per cell. Firefox has
seven warm opens per cell after correcting the menu identity. The
interval runs from the outbound RFB release to the native menu's pixels.

| Browser and visit order | R65 → R67 median, ms | R65 → R67 p90, ms |
| --- | ---: | ---: |
| Chrome, R65 first | 271.8 → 213.2 | 304.9 → 231.1 |
| Chrome, R67 first | 302.5 → 229.1 | 343.8 → 333.5 |
| Firefox, R65 first | 377.1 → 313.6 | 405.8 → 451.2 |
| Firefox, R67 first | 353.4 → 291.6 | 462.8 → 321.0 |

The original Firefox summary counted the first actual Dock-menu
open as warm. The first scripted shortcut opened the 184 × 160 Clock
menu in a fresh context, confirmed by the later X11 geometry probe.
The next click opened the 159 × 210 Dock menu for the first time and
produced the roughly 0.8-second measurements. The corrected table
omits both initial clicks in the old Firefox recordings. Focusing the
guest desktop first opens the Dock menu on the first attempted
shortcut. Firefox's corrected warm maximum for R67 was 456.2 ms.
One Chrome maximum increased even though its medians fell in both orders.
Chrome in both live modes and graphical Firefox passed their live
checks. The real X11 overlap fixture also passed movement, stacking,
and show/hide pixel checks. The independent guest check covered
release after first draw, menu hide, timeout, and a replaced menu.
The [R67 handoff](LIVE_DEMO_HANDOFF.md#run-the-r67-preview) includes
the release patch, accelerated snapshot, drivers, and raw timings.

### Joining a genuinely warm Firefox click to the native menu and browser canvas

The R68 diagnostic uses the R67 guest and focuses the desktop before
the first shortcut. The report matches each release by RFB packet
offset, prefix, X11 coordinates, and the timestamp on the native
Dock-menu event. It matches the corresponding noVNC rectangle by
its byte offset and observes the canvas commit. The total includes
24 warm swept opens per observation type across both visit orders.

The median guest wait from the X11 release timestamp to Docking's
callback ranged from 58 to 77 ms. The GTK popup call took 65–78 ms,
and popup return to first draw took 39–49 ms at the median. Browser
read through rectangle decode and canvas commit typically used
about 2 ms. Reading the full test region on animation frames
observed the update another 6–9 ms after commit at the median.
A small pixel sample after the matching display commit confirms the
input and guest draw stages still dominate. These probes measure
canvas commits and observations, which precede physical display
scanout.

R69 let the existing coalesced hover run during Control-only motion.
The release-to-pixels medians improved from 276 to 248 ms in one
order and rose from 249 to 293 ms in the reverse. R70 also paced
native noVNC motion inside the browser's known shelf input region
and retained the native button flush. The Dock-menu medians went
from 289 to 251 ms and from 254 to 275 ms. A plain right-click on
Clock went from 284 to 266 ms and from 261 to 293 ms. The burst
sweep usually sent two native motion packets under both pacings.
The lower packet ceiling did not give a repeatable latency gain
under this workload. R67 remains the serving release.

The corrected identity check, source, two-vCPU trace snapshot,
raw reads, and experiment drivers are in
`artifacts/live-checkpoint/docking-live-r68-firefox-input-research.tar`
on Longitude.

### Deferring shelf publication before a native right-click

R71 sends a four-byte hint through the existing shelf channel on a
right-button press inside the verified, uncovered shelf. The guest
defers redundant shelf publication until the native release callback
or a 160 ms timeout. noVNC still sends the original press and release.
The probe times the input and records which parts of a shelf draw run
between the X11 release timestamp and the Docking callback.

On the two Firefox Dock-menu runs, stock shelf publications accounted
for 25.8 and 23.6 ms of that interval at the median. The stock
publication overlapped one release by 73.9 ms. The diagnostic reduced
the median publication overlap to zero in both orders and deferred
28 and 30 publications. All 24 warm hints reached the guest before
the native handler. Coverage scans had zero median overlap.

Each cell gives the warm median in milliseconds for stock → hint, in
the indicated visit order. Firefox Dock used 12 warm opens per arm.
The other comparisons used eight. The analysis checks the selected
menu against the native dimensions and matches the release bytes
through the actual X11 callback.

| Browser and native menu | Visit order | X11 release to callback | Browser release to observed pixels |
| --- | --- | ---: | ---: |
| Firefox Dock | Stock first | 63.7 → 21.6 | 249.7 → 214.9 |
| Firefox Dock | Hint first | 67.3 → 22.3 | 249.8 → 225.8 |
| Firefox Clock | Stock first | 96.4 → 55.8 | 305.2 → 270.8 |
| Firefox Clock | Hint first | 65.5 → 60.1 | 261.5 → 277.9 |
| Chrome Dock | Stock first | 32.6 → 19.0 | 210.7 → 210.4 |
| Chrome Dock | Hint first | 24.7 → 12.0 | 192.4 → 214.2 |
| Chrome Clock | Stock first | 30.2 → 22.7 | 192.1 → 174.2 |
| Chrome Clock | Hint first | 30.0 → 16.3 | 178.8 → 181.2 |

Shelf publication contributes to input contention. A separate hint
improves callback latency more consistently than visible latency.
Firefox Dock p90 moves from 327.7 to 260.1 ms and 263.3 to 339.5 ms
in the two orders. R67 remains the serving release while the
hint-based change stays experimental.

The timing scripts, snapshot, pose table, joined reads and reports
are in `artifacts/live-checkpoint/docking-live-r71-before-native-input-research.tar`
on Longitude. The R68 archive carries the shared packet tracing helpers
and the R67 handoff carries the base image and serving scripts.

### Coalescing accelerated hover exports outside the GTK draw

R73 moves ordinary hover-frame serialization and publication to one GLib
idle callback. A newer GTK draw can replace the queued frame. GTK still
updates native geometry and hit regions in its normal callback. Initial
shelf paint, drag, and hide use the established path. The existing
browser hover presenter keeps animating between guest frames.

This diagnostic compares both settings inside the same two-vCPU R67
guest. Each arm and order has nine warm native releases. The trace
matches the real menu, X11 button event, and browser Canvas commit.
Timings are milliseconds from stock → idle.

| Menu | Visit order | X11 release to Docking callback | Browser release to visible |
| --- | --- | ---: | ---: |
| Firefox Dock | Stock first | 71.8 → 14.9 | 270.7 → 213.8 |
| Firefox Dock | Idle first | 61.1 → 12.4 | 281.1 → 214.2 |
| Firefox Clock | Stock first | 102.7 → 39.5 | 323.1 → 218.0 |
| Firefox Clock | Idle first | 70.7 → 40.8 | 248.1 → 259.0 |
| Chrome Dock | Stock first | 31.8 → 47.0 | 217.5 → 207.3 |
| Chrome Dock | Idle first | 53.9 → 13.9 | 217.2 → 218.7 |
| Chrome Clock | Stock first | 44.8 → 29.0 | 208.5 → 175.7 |
| Chrome Clock | Idle first | 21.5 → 61.1 | 185.3 → 243.7 |

For Firefox Dock, median inline export overlap between the X11
release and its Docking callback was 23–27 ms. Idle scheduling
eliminated that median overlap in both orders. Stock exported two
frames in the typical 180 ms leading up to the release and its
dispatch. The trial queued four frames and usually published
none during that same window. The Firefox Dock visible p90 fell
from 446 to 241 ms and from 298 to 263 ms.

Idle exports still overlapped the input wait in 24 warm opens
across the two browsers and menus. Eighteen of those exports started
after Docking had received the actual right-button press, with the
release still outstanding or waiting for dispatch. The largest
observed overlap was 56 ms. A targeted follow-up can delay those
exports using the native gesture state.

The pointer audit used 16 actual browser moves for each setting
and visit order. In both browsers every step reached and held the
target, with zero backward icon movements over one pixel. Chrome
median settle times stayed near 84 ms. Graphical Firefox medians
fell from 141 to 117 ms and from 155 to 143 ms in the two orders.
The audit observes browser canvas commands and animation-frame
timestamps.

The snapshot, capture sources, native trace reports, and comparison
drivers are in `artifacts/live-checkpoint/docking-live-r73-idle-shelf-research.tar`
on Longitude. Use the existing R67 image and the R68 and R71 trace
dependencies. The archived pose table matches R67 byte for byte.

### Comparing the packaged R74 preview

R74 limits idle publication to ordinary accelerated hover on the
existing bottom shelf. It coalesces the latest hover frame, cancels
pending work when the frame stream disconnects, and gives the already
scheduled native menu draw priority. Initial and unsupported renders,
active drags, and hide or drop transitions use the immediate path.

Fresh guests exercised both native menus after a pointer sweep in
both visit orders. The run focused the guest desktop before the first
shortcut and checked the expected menu's pixel count on every open.
Each build, scene, browser, and order has eight warm opens. Values are
milliseconds from R67 → R74. Timing starts at release in noVNC and
ends when the native menu is visible on the canvas.

| Browser and menu | Visit order | Median | p90 |
| --- | --- | ---: | ---: |
| Firefox Dock | R67 first | 288.5 → 255.9 | 349.6 → 318.6 |
| Firefox Dock | R74 first | 359.6 → 264.4 | 425.3 → 288.1 |
| Firefox Clock | R67 first | 294.5 → 253.0 | 492.7 → 293.6 |
| Firefox Clock | R74 first | 317.6 → 259.4 | 404.5 → 317.2 |
| Chrome Dock | R67 first | 223.3 → 226.2 | 310.4 → 277.4 |
| Chrome Dock | R74 first | 218.2 → 206.5 | 373.2 → 253.2 |
| Chrome Clock | R67 first | 178.6 → 202.6 | 218.2 → 221.5 |
| Chrome Clock | R74 first | 201.5 → 186.4 | 238.6 → 215.8 |

Both Chrome display modes, graphical Firefox, and the native
overlapping-window pixel test passed. The guest lifecycle check
verified newest-frame coalescing, clearing queued work on disconnect,
native menu draw priority, and synchronous active dragging. The source
received one line-wrap change after timing. The measured and formatted
versions have identical parsed Python syntax trees.

### Holding queued hover exports during the native right-button gesture

R75 compares R73-style idle publication with a hold between the
actual GTK right-button press and release callbacks. The hold keeps
only the latest queued frame and resumes through GLib's existing idle
queue. Native input, geometry, and drag handling run in both modes.
The real Clock menu was confirmed by its identity and GTK dimensions.
Each arm and visit order has nine warm opens in the same diagnostic
guest. Times are milliseconds from idle scheduling alone to idle
scheduling with the native hold.

| Browser | Visit order | Native release-to-callback median | Visible median | Visible p90 |
| --- | --- | ---: | ---: | ---: |
| Firefox | Idle first | 18.6 → 18.5 | 247.5 → 208.2 | 301.2 → 261.4 |
| Firefox | Native hold first | 33.9 → 17.9 | 222.5 → 220.7 | 267.0 → 247.0 |
| Chrome | Idle first | 50.6 → 28.6 | 222.0 → 180.8 | 305.4 → 226.2 |
| Chrome | Native hold first | 39.2 → 22.2 | 183.7 → 200.3 | 243.4 → 225.7 |

With the guard, none of the 36 warm releases overlapped an idle
export. Without it, the overlap reached 94.5 ms and 11 idle exports
started between the two native callbacks. The guarded runs deferred
15 idle callbacks. The trace found no new idle overlap from the GTK
popup return to the first native draw. Visible p90 fell in all four
comparisons. The reverse-order Chrome median increased by 16.6 ms.

The source, diagnostic snapshot, joined records, and assertions are
in `artifacts/live-checkpoint/docking-live-r75-native-right-hold-research.tar`
on Longitude. The capture uses the R67 image and the R68, R71, and R73
trace dependencies. The guard is a separate experiment from R74.

### Testing the right-button hold in a packaged guest

R76 applied the native hold to all accelerated right-clicks and
added a 180 ms recovery timer for a press without a delivered release.
The exact guest verified immediate release, timeout, duplicate press,
and disconnect. Both Chrome modes confirmed that holding a right
button, moving away, and releasing leaves native hover usable.
Graphical Firefox, native window overlap, and all 19 website checks
passed. The exported pose table matched R74 byte for byte.

Fresh Chrome and Firefox visits compared both builds in both orders.
Every measured popup matched the intended native menu by pixel count.
Each cell is eight warm samples and shows R74 → R76 in milliseconds.

| Browser and menu | Visit order | Median | p90 |
| --- | --- | ---: | ---: |
| Chrome Clock | R74 first | 186.3 → 180.0 | 219.9 → 216.1 |
| Chrome Clock | R76 first | 235.9 → 203.5 | 384.7 → 309.6 |
| Firefox Clock | R74 first | 405.2 → 244.5 | 509.4 → 306.0 |
| Firefox Clock | R76 first | 255.7 → 249.2 | 308.0 → 296.1 |
| Chrome Dock | R74 first | 198.9 → 232.4 | 259.0 → 293.5 |
| Chrome Dock | R76 first | 215.5 → 189.8 | 251.5 → 283.7 |
| Firefox Dock | R74 first | 458.1 → 462.7 | 716.0 → 563.1 |
| Firefox Dock | R76 first | 253.2 → 277.2 | 321.1 → 389.8 |

During the first Firefox pair, a host observation showed 49% CPU
pressure over 10 seconds and other active processes. The unusually
slow absolute timings in that pair describe a loaded host. The
separate R75 same-guest trace establishes the export overlap directly.

The Clock median and p90 improved in all four packaged comparisons.
Chrome Dock p90 rose by 32–35 ms in both orders, and Firefox's reverse
Dock p90 rose by 69 ms. The general-purpose hold stays experimental.
R78 tests applying the hold only to a plain right-click. The native
Control-right shortcut already has the R74 scheduling for its Dock menu.

The exact snapshot, patch, and timings are in
`artifacts/live-checkpoint/docking-live-r76-native-menu-hold-research.tar`
on Longitude. It uses the existing R74 EROFS, reduced-motion snapshot,
and pose table.

### Reopening the native Tour files folder

On the packaged R74 preview, five alternating open and close
cycles used the real Clock Calendar and the Tour files pin in Chrome.
The Calendar's four warm opens ranged from 52 to 218 ms with a
115 ms median. Tour files took 7.54 seconds on its first open and
6.37–6.80 seconds on the next four opens. The timer stopped at the
matching native window pixels on the browser canvas. X11 identified
the actual Tour files window as PCManFM. The process was absent
before the first open and after the first and last closes.

A pilot used fresh R74 guests in Chrome on Latitude through the
forwarded website, while Longitude ran a separate benchmark. The
second guest used the normal PCManFM daemon mode. Its PID remained
the same across actual window closes, and it had no visible file
manager window before the first click. The browser still ran the
normal Docking folder pin.

| Latitude trial | First open | Warm min / median / max |
| --- | ---: | ---: |
| Regular launch | 11.51 s | 7.59 / 8.61 / 14.81 s |
| Resident PCManFM | 17.49 s | 9.34 / 11.08 / 13.43 s |

The pilot used a single visit per mode with three warm opens each.
It confirms that keeping the native process resident does not
eliminate the multi-second wait. Upstream initializes GTK in each
client before forwarding the request to the resident process.
The resident process also builds a new native window on reopen.
[Debian PCManFM manual](https://manpages.debian.org/trixie/pcmanfm/pcmanfm.1.en.html)
[PCManFM client and server startup](https://github.com/lxde/pcmanfm/blob/master/src/pcmanfm.c#L199-L262)

The original Longitude run, expanded observations, and Latitude
pilot are in `artifacts/live-work/popup-position` on Longitude.

### Limiting the hold to a plain right-click

R78 leaves Control-right on the existing Dock-menu scheduling.
The exact guest preserved canceled-gesture recovery, hover,
dragging, applet and folder operation, and overlapping windows in
both browsers. All 19 website tests passed.

Both visit orders measured eight genuine warm opens per scene and
build. The table shows R74 → R78 in milliseconds.

| Browser and menu | Visit order | Median | p90 |
| --- | --- | ---: | ---: |
| Chrome Clock | R74 first | 300.0 → 290.4 | 350.4 → 341.7 |
| Chrome Clock | R78 first | 337.7 → 313.6 | 434.7 → 488.0 |
| Firefox Clock | R74 first | 318.6 → 241.8 | 389.4 → 265.8 |
| Firefox Clock | R78 first | 333.3 → 262.8 | 472.8 → 310.3 |
| Chrome Dock control | R74 first | 290.8 → 331.0 | 361.5 → 412.4 |
| Chrome Dock control | R78 first | 323.5 → 406.0 | 395.5 → 486.7 |
| Firefox Dock control | R74 first | 558.2 → 366.6 | 783.8 → 528.8 |
| Firefox Dock control | R78 first | 370.9 → 232.7 | 472.8 → 286.8 |

The Clock median improved in every comparison. The Chrome p90 gain
reversed, and the Control-right comparison moved substantially in
opposite directions in the two browsers although the hold was
bypassed. These runs took place under heavier host load than the R74
release runs. R74 remains the serving preview.

The source patch, exact snapshot, browser checks, and raw timings
are in `artifacts/live-checkpoint/docking-live-r78-applet-menu-hold-research.tar`
on Longitude. Reuse the R74 EROFS, reduced-motion snapshot, and
native pose table.

The same-guest Latitude comparison kept one PCManFM daemon and
alternated the real Docking pin with a test-only request on an open
loopback channel. The channel had already started before timing.
Its 3–24 ms acknowledgment included delivery to the helper and
hand-off to the native PCManFM socket. The first direct open was
9.19 s. The two warm direct opens took 4.32 and 4.41 s. The three
normal warm opens in the same guest took 4.75–5.37 s. A separate
diagnostic which launched a new Python process per request was
discarded because process startup inflated its own timing.

On Longitude, the same comparison added an observer of Openbox's
native managed window list. The native application was the real
PCManFM Tour files window. Each of the two warm direct opens added
one window to the list. Hand-off acknowledgment took 2–6 ms.

| Warm direct open | Request to managed X11 window | Request to visible browser pixels | Remaining interval |
| --- | ---: | ---: | ---: |
| First repeat | 1,632 ms | 2,266 ms | 634 ms |
| Second repeat | 1,520 ms | 2,167 ms | 647 ms |

The native managed-window interval contains file manager work and
X11 window handling. The remaining interval includes native painting,
compositing, and framebuffer delivery. The trace does not assign all
of that interval to VNC. The three warm normal Docking launches in
the same resident guest took 2.61–3.02 seconds. Reusing the process
and shortening the launch hand-off still leave the main wait.

The next probe minimized the real PCManFM window using X11, then
alternated the Docking pin with the diagnostic channel. The same
native window ID handled all six opens. The direct path restored
initial pixels in 565–827 ms, and the native pin restored initial
pixels in 1.31–1.48 seconds. There was no new managed window on
either warm direct open.

A stricter repeat required 10,000 of 11,250 sampled pixels in the
file view to change from the cleared wallpaper region. It also
waited for the screen to clear before reopening. Again the same
native X11 window handled every open. The two warm direct restores
first changed pixels after 0.82 and 0.86 seconds, then completed
the sample region at 1.64 and 1.48 seconds. The two normal Docking
pin restores took 2.84 and 2.33 seconds to complete that region.
These tests use real minimization and leave ordinary window close
behavior as the current preview ships it. Reuse helps with first
feedback. There is still a substantial native paint and
presentation interval before the folder view is ready.

The data and scripts from the PCManFM experiments are in
`artifacts/live-checkpoint/docking-live-r77-r85-file-manager-research.tar`
on Longitude. The normal pin, resident-process test, fixed
diagnostic channel, native managed-window timing, and reuse
comparisons all used the released R74 guest.

### Profiling construction of a fresh PCManFM window

An ARM64 interposer ran inside the real resident PCManFM process.
It recorded CPU stack samples and selected GTK and X11 calls while
the released R74 browser activated the same folder. The capture
saved its data from the application's normal window-present path.
The last two warm direct opens registered with Openbox after 1,664
and 1,682 ms, then reached the sampled browser pixels another 516
and 663 ms later.

| Work before Openbox registered the window | Warm open 1 | Warm open 2 |
| --- | ---: | ---: |
| Union of timed GTK show calls | 369 ms | 411 ms |
| Union of synchronous XCB replies | 19 ms | 67 ms |
| Menu XML parsing | 12 ms | 16 ms |

GTK and GObject held 190 of the 314 resolved CPU samples before
registration. Stack samples included object creation, action and
property setup, and ordinary widget construction. After registration,
synchronous XCB waits took 83–107 ms and the measured Pango layout
paint calls took about 5 ms. These wrapper spans cover named calls.
The intervening time also includes native layout, painting, and
compositor work.

### Testing standard GTK icon caches and VNC encodings

The R74 guest had no Adwaita or hicolor icon cache. The R87 process
generated both with the installed GTK cache tool, then started
PCManFM. The two caches were 38,172 and 892 bytes. Each visit had
two warm direct opens and two warm Docking opens. Median direct
open times changed from 2.46 to 2.45 s in one visit order and
2.10 to 2.38 s in the other. The median time before X11 registration
rose with the cache in both orders. The released image retains its
existing icon loading.

The R88 comparison negotiated and verified the real rectangles for
three encodings in one running guest. Each encoding had four warm
direct opens. Byte counts are RFB payload bytes
received by the browser from the request through observation.

| Encoding | Median request to visible pixels | Median before X11 registration | Median remaining interval | Median RFB bytes |
| --- | ---: | ---: | ---: | ---: |
| Hextile | 2,647 ms | 1,872 ms | 811 ms | 80,381 |
| Raw | 2,772 ms | 1,844 ms | 944 ms | 2,571,330 |
| Tight | 3,253 ms | 2,000 ms | 1,060 ms | 247,309 |

Medians are computed separately for each column. Hextile is the
existing accelerated encoding and keeps the settings already used
by the preview.

### Preparing an empty replacement after a normal close

The R90 diagnostic let the previous native window close normally,
then prepared a fresh, empty GTK window while the folder was closed.
The two test arms used the same daemon, interposer, and two-second
pause after each close. Timing required the complete sampled folder
region. The prototype consumed a prepared object on every warm open
in both orders. The unprepared control created its window on demand.

| Visit order | Docking median open, control → prepared | Direct median open | Median close |
| --- | ---: | ---: | ---: |
| Control first | 3,268 → 3,103 ms | 2,459 → 1,969 ms | 298 → 378 ms |
| Prepared first | 2,865 → 2,006 ms | 2,446 → 1,478 ms | 288 → 255 ms |

Each open cell has two warm samples. Each close cell has four.
The measured close comparison includes Playwright input dispatch.
The gains support moving construction out of the open action.
They still leave native tab setup and full painting in the path.

The R91 comparison builds PCManFM 1.4.0 from the exact Debian
source release used by the guest. Its source patch prepares the
empty shell after closing and takes it out of PCManFM's active
window list until the standard open path uses it. Normal window
size, actions, tab creation, present, and settings logic stay on
that path. The preloader prototype is diagnostic evidence.
[Debian PCManFM source release](https://packages.debian.org/source/trixie/pcmanfm)

In the completed stock-first comparison, median warm Docking-click time
fell from 3,542 to 2,794 ms and direct-request time from 3,044 to
1,923 ms. Median close changed from 750 to 766 ms. Each warm open
median represents two opens, and every shown window had a new X11 ID
and the fully painted sampled region. Cold direct opens took 5,713
and 5,882 ms, respectively.

The reverse order stopped at a post-close framebuffer assertion in the
prepared arm. The X11 tree already showed the original folder window
had closed, with one empty prepared window and the private GTK group
leader left. A repeat should verify native destruction and measure
framebuffer repaint independently. The prepared executable remains
experimental. R74 continues to serve the ordinary file manager.

The Longitude archive
`artifacts/live-checkpoint/docking-live-r86-r91-folder-preparation-research.tar`
contains the probes, traces, patch, exact Debian source and checksums,
ARM64 binaries, and the signed-archive package list for the build sysroot.

### Verifying the prepared window with the pointer off the shelf

The R91 timeout screenshot showed a Docking hover thumbnail after the
file manager had closed. The thumbnail overlapped the sampled folder
region. R92 moved the pointer to the desktop before closing, used separate
thresholds for a fully painted folder and the restored desktop, and checked
that the exact closed X11 window ID was gone. Both visit orders completed.

| Visit order | Warm Docking median, stock → prepared | Warm direct median | Median close |
| --- | ---: | ---: | ---: |
| Stock first | 2,927 → 2,210 ms | 2,228 → 1,449 ms | 639 → 675 ms |
| Prepared first | 2,935 → 2,348 ms | 2,346 → 1,307 ms | 619 → 660 ms |

Both builds started as resident daemons. Each warm-open cell has two
samples of that input. The source-level preparation improves open time
and adds 36–41 ms to the median measured close in the controlled runs.

### Preparing the first file window in the snapshot

R93 starts PCManFM in the accelerated snapshot and waits for its empty
replacement window to be ready. The exact Tour files URI sends a fixed
request to PCManFM's existing local socket. Other targets and the fallback
use the same GIO launcher. The file manager keeps the ordinary GTK open,
file operations, and destroy paths. The accelerated snapshot grew from
52,710,120 to 54,728,129 bytes. The native dock pose table is byte-identical.

The Chrome driver clicked the ordinary folder pin four times per visit.
The first click followed the guest-ready state. The other three followed
a normal close, verified by both the canvas and the exact X11 window ID.
Every folder rendered its contents before timing stopped. R74 starts the
stock file manager on demand, as its release normally does.

| Visit order | First Folder click, R74 → R93 | Median warm click | Median close |
| --- | ---: | ---: | ---: |
| R74 first | 7,920 → 2,610 ms | 6,488 → 1,623 ms | 797 → 659 ms |
| R93 first | 7,820 → 2,651 ms | 6,738 → 1,554 ms | 788 → 764 ms |

The ordinary pin also opened the folder after the test stopped the
resident file manager in both R93 visits. The file manager still takes
roughly 1.6 seconds to fully paint a warm window. Tab setup and display
work remain on the click path. The reduced-motion snapshot uses the
stock file manager.

### Preparing the Tour files tab inside the hidden window

R94 compared an empty prepared window with one that also held the real
Tour files tab. Each arm used the same instrumented native PCManFM build.
The benchmark clicked the normal Docking pin, waited for the contents to
paint, and checked that each closed window was destroyed in X11. All
eight opens in the tab arm consumed a prepared tab. The first prepared
window was unmapped until the click.

| Visit order | First click, empty → tab | Median warm click | Median close |
| --- | ---: | ---: | ---: |
| Empty first | 2,288 → 1,993 ms | 1,650 → 1,258 ms | 666 → 722 ms |
| Tab first | 2,555 → 1,839 ms | 1,623 → 1,362 ms | 681 → 700 ms |

The click-time tab attachment took 465–508 ms in the empty-window arm.
Reusing the tab removed that work. The synchronous GTK show phase rose
from 129–136 ms to 277–333 ms because there were actual children to
show. Configuration and present took about 1–2 ms in both arms. These
native spans do not cover click dispatch, asynchronous drawing, X11
composition, or browser paint. The remaining end-to-end wait needs a
trace across those boundaries before assigning it to one component.

### Comparing the packaged R95 preview

R95 removed the diagnostic instrumentation and captures the session after
the hidden native folder tab finishes loading. The disk image, native
snapshot, and dock pose table match R93. The accelerated snapshot grew
from 54,728,129 to 55,383,248 bytes.

| Visit order | First click, R93 → R95 | Median warm click | Median close |
| --- | ---: | ---: | ---: |
| R93 first | 2,766 → 2,670 ms | 1,724 → 1,367 ms | 657 → 717 ms |
| R95 first | 2,433 → 2,083 ms | 1,666 → 1,235 ms | 642 → 707 ms |

Each visit used four ordinary clicks, with three warm opens after a verified
normal close. The test checked the painted folder region and verified
that the old X11 window was destroyed. The restored guest opened two
subdirectories added while the next tab was hidden, using double-clicks
on the visible PCManFM grid. It also opened Tour notes through the standard
PCManFM request. Chrome in both display modes, graphical Firefox, and
window overlap checks passed. [Current handoff](LIVE_DEMO_HANDOFF.md#current-release-r95)
