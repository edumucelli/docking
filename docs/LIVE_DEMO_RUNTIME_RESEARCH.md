# Runtime options for the live Docking demo

Source audit, November 28, 2026. The compact reference is Docking 2.35.0 on
Debian ARM64 at 960×540 with 12 pins, TigerVNC, noVNC 1.7.0, and one guest CPU.
Its five Firefox sweeps recorded a median of 17 changes in the shelf region
over 3.6 seconds. The earlier Xorg fbdev experiment opened the Clock menu
faster but showed fewer shelf changes in cursor-free sampling. These numbers
count visible changes in one region and can include other applet repaints.
[Compact and framebuffer measurements](LIVE_DEMO_LATENCY_RESEARCH.md#compact-starter-shelf),
[Guest startup](../website/live/session.sh),
[Browser dependencies](../website/package.json)

## Experiments on the existing guest

1. **Test shared worker transport with one CPU.** Serve an isolated test page
   with `Cross-Origin-Opener-Policy: same-origin` and
   `Cross-Origin-Embedder-Policy: require-corp`. Use the same compact snapshot
   for `worker: true, shared: true` and `worker: true, shared: false`. Check
   `crossOriginIsolated`, `vm.transport`, and `vm.stats().cpus` on both.
   The pinned SDK's shared ring can deliver host-to-guest vsock packets at
   a guest clock read during work. It also uses messages in some states,
   and guest-to-host vsock packets still use messages. This could shorten
   input delivery while leaving expensive guest painting and frame encoding.
   The earlier two-CPU comparison varied scheduling as well.
   [Unkernel shared worker transport](https://github.com/pithings/unkernel/blob/3b71fa5/.agents/js.md#L462),
   [Cross-origin isolation headers](https://html.spec.whatwg.org/multipage/browsers.html#cross-origin-opener-policies)

2. **Measure JIT behavior during cold and warm interaction.** Keep the default
   JIT as the reference. Record `vm.stats().jit` before and after each sweep,
   especially `maxCompileMs`, total `compileMs`, `compiled`, `freed`, `retained`,
   and `refused`. A separate `jit: false` trial distinguishes compile stalls
   from interpreter throughput. If warm traces show repeated fallback or a
   single expensive Pixman routine, symbolize the profile and check its tier
   before rebuilding Unkernel. The pinned release interprets scalar and
   AdvSIMD floating-point operations even within compiled blocks. Its JIT counters
   describe compilation, while the earlier guest instruction samples describe
   where instructions ran. Use the SDK's time sampling with the shared-memory
   kernel for a separate attribution trial.
   [Pinned runtime and JIT limitation](https://github.com/pithings/unkernel/blob/v0.2.0-261127-3b71fa5/README.md#-known-limits),
   [JIT counters](https://github.com/pithings/unkernel/blob/3b71fa5/js/core/jit.ts#L59),
   [Profiler source](https://github.com/pithings/unkernel/blob/3b71fa5/js/core/profile.ts)

3. **Test Pixman's scalar dispatch.** Start one guest with
   `PIXMAN_DISABLE=arm-neon` in the session environment and one with the same
   libraries and default dispatch. The flag is applied at process startup,
   so capture fresh snapshots or compare cold boots after identical warm-up.
   Emulation can change which implementation is fastest. Compare output
   fidelity as well as wall time and profile both Docking and the display
   processes. If a scalar path wins, repeat with the flag scoped to the
   process that accounts for the improvement.
   [Pixman ARM64 dispatch test flag](https://www.mail-archive.com/pixman%40lists.freedesktop.org/msg04304.html),
   [Direct display instruction profile](LIVE_DEMO_LATENCY_RESEARCH.md#direct-framebuffer-comparison)

4. **Test affinity only when two independent processes compete.** The previous
   two-CPU trial had no consistent shelf improvement. If a time profile shows
   Docking and the display server both runnable through long gaps, try one CPU
   for each with `taskset` inside an isolated two-vCPU guest and compare against
   the same SMP guest without affinity. Also test the default one-vCPU setup.
   Sample the per-CPU JIT counters since each CPU has a host JIT. Restore needs
   a snapshot captured with the matching CPU count and kernel build.
   [Unkernel SMP and snapshot details](https://github.com/pithings/unkernel/blob/3b71fa5/.agents/js.md#L116),
   [Linux CPU affinity](https://docs.kernel.org/admin-guide/cgroup-v1/cpusets.html)

## Display paths that keep the native app

| Path | First experiment and limits |
| --- | --- |
| **Virtual DRM device with a texture scanout** | The pinned `v0.2.0-261127-3b71fa5`, also the latest tagged release listed on November 28, has `gl: true, gpu: true, display: { width: 960, height: 540 }`. Verify `eglinfo -B -p gbm` reports `virgl`, then bring up `kmscube` and verify `vm.gl.gpu.drawFrame(ctx)` presents a real scanout. The compositor can then blend using the browser's WebGL2 renderer. `gl: true` with Xvfb alone uses `virpipe` and GL readback. `gpu: true` alone offers 2D DRM scanout buffers as a software control. Use a cold boot for the running 3D desktop experiment since active virtio-gpu resources block snapshots in this release. [Unkernel release](https://github.com/pithings/unkernel/releases/tag/v0.2.0-261127-3b71fa5), [GL and texture scanout](https://github.com/pithings/unkernel/blob/v0.2.0-261127-3b71fa5/README.md#gl-in-the-guest-browsers), [Virtual device snapshot blockers](https://github.com/pithings/unkernel/blob/3b71fa5/js/core/virtio-gpu.ts) |
| **Xorg modesetting or a Wayland desktop** | For continuity with the current X11 demo, try Xorg's `modesetting` driver and verify glamor in the log before starting the same Openbox/Docking session. For native Wayland, try Trixie's Sway `1.10.1-2` and wlroots 0.18 with the DRM backend, working libseat/input, `GDK_BACKEND=wayland`, and the `GtkLayerShell` GIR. Confirm output, layer-shell, and app tracking. Retain the xterm pin through Xwayland or use a Wayland terminal for the first test. Compare its GLES2 renderer with a software control. Cairo still draws Docking's images and animations in the guest. The test asks how much compositing and presentation cost the GPU removes. The pinned Vulkan/WebGPU path is exercised by GTK 4 upstream and adds no direct acceleration to this GTK 3 Cairo renderer. [Xorg modesetting manual](https://manpages.debian.org/trixie/xserver-xorg-core/modesetting.4.en.html), [Trixie Sway package](https://packages.debian.org/trixie/sway), [Native Wayland backend](../docking/platform/backends/wayland/services.py), [Docking renderer](../docking/ui/renderer.py), [Pinned Vulkan path](https://github.com/pithings/unkernel/blob/v0.2.0-261127-3b71fa5/README.md#vulkan-in-the-guest-browsers-with-webgpu) |
| **Browser compositor with per-surface updates** | Unkernel's upstream page pins `wland` `0.1.0-261125-0023837`. Its static guest relay can forward Wayland with `--link vsock:2:PORT --buffers kwshm`. The browser compositor reads damaged surface pixels from shared guest files and can leave the wallpaper and unrelated windows alone. Try a browser-run real GTK 3 window first, followed by Docking's reduced backend. The pinned compositor's globals omit layer-shell and foreign-toplevel. Preserving native dock placement, window tracking, and popups requires those roles or a compositor arrangement that provides them. X11 apps need Xwayland plus xwayland-satellite. Measure GTK render time and bytes uploaded per commit before extending the protocol. [Upstream version pin](https://github.com/pithings/unkernel/blob/3b71fa5/web/package.json#L28), [wland relay](https://github.com/pithings/wland#relay), [Pinned compositor globals](https://github.com/pithings/wland/blob/0023837/core/src/compositor.zig#L15), [Docking backend selection](../docking/platform/backends/selection.py#L297) |
| **Framebuffer with damage-driven uploads** | The earlier fbdev test traded quicker menu opens for slower shelf updates. For a narrower direct display test, reuse the RGBA output buffer and present only a new `frameSeq`. `requestFrame()` lets the worker supply the latest image without a round trip for every paint, and the shared transport has a triple buffer. `frame()` still converts a full XRGB image. A real damage protocol can reduce work by sending a surface or dirty rectangles, which requires a guest producer that knows the damage. Measure the total copied bytes before spending effort on the browser upload. [Worker shared framebuffer](https://github.com/pithings/unkernel/blob/3b71fa5/js/core/worker-shared.ts#L73), [Pinned worker frame API](https://github.com/pithings/unkernel/blob/3b71fa5/js/core/worker-host.ts), [Earlier framebuffer comparison](LIVE_DEMO_LATENCY_RESEARCH.md#direct-framebuffer-comparison) |

GTK 3.24 Broadway can also display native GTK windows in a browser using
HTML5 and WebSockets. It can serve as a reduced Docking experiment if the
application runs against `GDK_BACKEND=broadway`. A full desktop equivalent
needs Docking's native window-system capabilities and the other applications
that currently run on the guest X display. Greenfield can composite either
applications compiled for its WebAssembly runtime or native processes forwarded
by a host proxy. The native path encodes surfaces through GStreamer and decodes
them in the browser. wland's guest memory relay is a closer fit for the static,
entirely in-browser Unkernel setup.
[GTK 3 Broadway](https://docs.gtk.org/gtk3/broadway.html),
[Docking backend selection](../docking/platform/backends/selection.py),
[Greenfield compositor design](https://greenfield.app/pages/design/#encoding-pipeline)

### Guest texture scanout check

The pinned SDK started the existing fbdev test image with one guest CPU,
`worker: true`, `gpu: true`, and `gl: { eager: true }`. Mesa 25.0.7 reported
the `virgl` GBM driver. The ARM64 `kmscube` program opened `/dev/dri/card0`
and displayed colored pixels through a 320×240 `GpuRenderer` scanout. The
browser presented two new scanout textures through `drawFrame()` and the
virtual GPU reported zero errors. Headless Chromium used SwiftShader
for WebGL, so the check establishes the texture path on this guest.
A separate headless browser check selected this workstation's Intel HD 4400
with `EGL_PLATFORM=surfaceless` and ANGLE's `gl-egl` backend. That check
created a browser WebGL2 context. The 960×540 guest then used the same
physical renderer with Xorg's modesetting and glamor drivers. Its log
confirmed glamor initialization on virgl and the browser drew the Xorg
scanout as a texture. The software WebGL run showed the twelve-item
shelf, and the physical WebGL run showed the wallpaper. Both reached
the 90-second deadline before the session readiness check passed.

With a longer deadline, the physical GPU prototype loaded the full website
preview and passed the real Docking session readiness check. Four 3.6-second
pointer sweeps produced 8, 12, 12, and 9 visible changes in the shelf region
above the cursor. Their longest gaps were 744, 555, 571, and 779 ms. The
clipped TigerVNC preview, measured next with the same browser and sweep,
produced 16, 20, 22, and 29 visible changes, with longest gaps of 612, 539,
466, and 342 ms. The first sweep warmed each renderer. The GPU run used a
separate image and cold startup, and the two runs exercised hover only.
The default website preview uses the clipped TigerVNC compositor.
[Unkernel GL and scanout](https://github.com/pithings/unkernel/blob/v0.2.0-261127-3b71fa5/README.md#gl-in-the-guest-browsers)

## Native streaming control

Run the same compact native Docking session on a Linux host at 960×540,
preferably using the same ARM64 userland versions. Start with TigerVNC and
noVNC on loopback through Websockify to keep RFB encoding and browser decode
close to the reference. A large improvement would identify guest execution
and its transport as the combined cost worth removing. Record native frame
times too, to split those costs from RFB. Xpra 7.0 with HTML5 v20 is a second
control if browser presentation still lags. Host streaming requires a live
Linux process per session and is a benchmark for the static site's
client-side design.
[Websockify bridge](https://github.com/novnc/websockify),
[Xpra 7.0](https://github.com/Xpra-org/xpra/releases/tag/v7.0),
[Xpra HTML5 v20](https://github.com/Xpra-org/xpra-html5/releases/tag/v20)

### Native TigerVNC measurement

On the same workstation, the packaged Docking `2.35.0-1` ran natively on
Debian Trixie amd64 in a private desktop with the same 12 pins, 960×540
geometry, Openbox, xcompmgr, and TigerVNC frame-rate setting of 30. The
standalone browser page used the demo's noVNC 1.7.0 with compression level
zero over a loopback WebSocket-to-Unix-socket bridge. The native package and
libraries were amd64 and the page had no homepage content. The comparison
combines execution and transport differences.
[Guest session](../website/live/session.sh),
[Browser noVNC setup](../website/live/desktop.mjs),
[TigerVNC frame-rate option](https://manpages.debian.org/trixie/tigervnc-standalone-server/Xtigervnc.1.en.html)

| Firefox ESR 153.7 | Native result |
| --- | --- |
| Cursor-free shelf changes in five 3.6-second sweeps | 34, 26, 25, 22, 25. Median 25, compared with 17 in the earlier compact guest trial. |
| Longest gap in the five shelf sweeps | 371 ms, compared with 1,187 ms in the earlier compact guest trial. |
| Warm Clock context-menu open, ten trials | 109–441 ms. Median 348 ms. Escape dismissed the menu after each trial. |

The browser logged 53–78 pointer moves per native sweep and a 95th-percentile
animation-frame gap of 101–150 ms. Instrumentation sampled after noVNC canvas
drawing. The shelf counts include any changes in the sampled pixels, and the
browser frame gaps limit this run as a throughput measurement. The menu
timer began at browser mousedown and detected the visible crop after the
browser automation acknowledged the click. Those timings are upper bounds.
Chromium did not reach RFB readiness in the isolated harness, so the menu
trial used Firefox ESR. [Compact guest comparison](LIVE_DEMO_LATENCY_RESEARCH.md#compact-starter-shelf)

TigerVNC reported about 59.9 MiB of RFB framebuffer data across 175 native
updates for the first browser connection. Tight indexed RLE accounted for
58.0 MiB. The encoded rectangles totaled 77.3 megapixels, equivalent to 85% of
one 960×540 raster per update on average. Rectangles can overlap, so that
ratio measures encoded pixel work. The native session still encoded much more
than the visible shelf region, which makes damage-limited output a candidate
for further testing.

For each comparison, run the same cursor-free sweep, first hover, Clock menu,
and terminal launch with the guest at the same resolution and warm-up state.
Record the median and 95th-percentile latency, longest repaint gap, missed
actions, and transferred bytes. Sample visible shelf pixels independently of
the cursor and keep screenshots or synchronous GPU readbacks out of the
presentation loop.
