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
