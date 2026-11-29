# Benchmarking Docking

Researched November 29, 2026.

This initiative covers desktop Docking, including nonvisual Python work,
rendering, interaction latency and resource use. The developer module will
live under `tools/benchmarks/`. The first runs report measurements. Repeated
baselines will inform any regression thresholds. The `perf/live-preview`
branch supplies a case study for the desktop suite. Benchmarking the website
preview in a browser is a follow-up.

Use pyperf for repeatable component and Cairo timings. Start desktop timings
with the existing isolated X11 harness and its Xvfb and Metacity session.
The harness supplies the session, seeded profile, input and correctness
checks. The benchmark module supplies timing and raw observations.
[X11 harness](../tests/visual/backends/x11/run.py),
[Running pyperf](https://pyperf.readthedocs.io/en/stable/run_benchmark.html)

## First published baseline

Cover all eight areas below in the first release of benchmark results. Use a
small dock profile and a busy profile with more launchers, tracked windows,
and applets. Grow catalog, search and folder fixtures independently so each
workload says which input was scaled. Run filesystem and desktop scenarios
inside a private profile with seeded data and fixture applications.
[X11 test setup](../tests/visual/backends/x11/run.py),
[Native scenario registry](../tests/visual/shared/linux/scenarios.py)

| Area | Workload and primary measurements |
| --- | --- |
| Process lifecycle | Fresh process to first dock pixels and functional readiness. Measure shutdown to exit separately. After settling, measure idle CPU, RSS and redraws with the dock visible and auto-hidden. [X11 startup and shutdown checks](../tests/visual/backends/x11/run.py#L422) |
| Layout and rendering | Build geometry and draw a fixed hover sweep with real pixbufs. Measure layout time and paint time. Cover a warm icon cache and a rebuild, and include a dense shelf and 2× offscreen rendering. [Layout implementation](../docking/core/layout.py#L178), [Cairo visual fixtures](../tests/visual/rendering/render_cases.py) |
| Pointer, tooltips and visibility | Time hover zoom, tooltip appearance and content changes, and auto-hide reveal. Record first visual response and frame gaps during active motion. [X11 interaction scenarios](../tests/visual/backends/x11/run.py#L540) |
| Menus, window previews and window actions | Time context-menu open, fixture-app launch, minimize and restore. Measure window preview appearance, thumbnail capture and card updates. [X11 interactions](../tests/visual/backends/x11/run.py#L540), [Preview GTK tests](../tests/visual/rendering/test_preview_gtk.py) |
| Global Search | Time headless matching and result merging on a fixed query corpus with exact, fuzzy and missing matches. Measure time to results in the search UI with local providers. [Matcher](../tests/search/test_matcher.py), [Search coordinator](../tests/search/test_coordinator.py), [Search UI tests](../tests/search/ui/test_window.py) |
| Application discovery and window tracking | Discover a generated `.desktop` catalog, then replay batches of window-open, focus and close events. Measure discovery time and the cost of reconciling running items. [Registry tests](../tests/platform/applications/test_registry.py), [Dock model tests](../tests/platform/test_model.py) |
| Files, stacks and persistence | Time folder enumeration, folder and applet stack opening and scrolling, recent-file filtering, and load and save of a seeded dock layout. [Folder browser tests](../tests/ui/test_folder_browser.py), [Stack GTK tests](../tests/visual/rendering/test_stack_gtk.py), [Recent-file tests](../tests/search/services/test_recent_files.py), [Config tests](../tests/core/test_config.py) |
| Applets and tray | Time a System Monitor update using deterministic sensor values, and a burst of StatusNotifier icon updates using fixture pixmaps. Compare idle resource use with a fixed set of applets enabled. [System Monitor sampling tests](../tests/applets/test_systemmonitor_sampling.py), [StatusNotifier tests](../tests/platform/test_status_notifier_backend.py) |

### Tooltip, stack and window preview scenarios

- **Tooltips.** Measure pointer entry to the first visible tooltip for a plain
  launcher label and a rich applet tooltip. Measure unchanged-content
  repositioning and content replacement during a sweep across adjacent items.
  Check that the final tooltip belongs to the hovered item and that opening a
  stack suppresses queued tooltips. [Tooltip manager](../docking/ui/tooltip.py#L303),
  [Tooltip tests](../tests/ui/test_tooltip.py),
  [Native tooltip check](../tests/visual/backends/x11/run.py#L540)
- **Stacks.** Use pinned folders and applet providers with seeded content,
  including a Recent Files stack with thumbnails. Measure activation to the
  first selectable entry, visible thumbnail readiness where applicable, and
  scrolling or refresh in an overflowing stack. Compare first open, repeat
  open and explicit prewarming with cache state recorded. Keep the configured
  hover or click trigger fixed for each case. [Stack controller](../docking/ui/stack.py#L369),
  [Stack GTK cases](../tests/visual/rendering/test_stack_gtk.py),
  [Recent Files GTK stack](../tests/visual/rendering/test_recentfiles_stack_gtk.py)
- **Window previews.** Measure hover to the first visible preview card and to
  the first captured thumbnail with one and several fixture windows. Keep the
  hover delay fixed and include it in the user-facing measurement. Record
  fallback artwork separately. Use the GTK fixture to time card construction,
  reuse and updates when tracked windows change. Add an isolated X11 scenario
  with known window pixels to exercise actual thumbnail capture.
  [Preview GTK cases](../tests/visual/rendering/test_preview_gtk.py),
  [X11 capture cases](../tests/platform/test_x11_previews.py)

## What Docking already measures

`tools/benchmark.py` measures geometry, hover, blur and renderer paths with 40
warmups and 400 timed calls in one process. Its JSON contains summaries. The
script freezes the animation clock and supplies fake icons and a paint
fallback. The renderer cases create an image surface and Cairo context inside
the timer, so their elapsed time includes allocation. All 11 cases and the
real-pixbuf Cairo hover fixture passed a smoke check with `DISPLAY` and
`WAYLAND_DISPLAY` unset. [Current sampler](../tools/benchmark.py#L235),
[Renderer cases](../tools/benchmark.py#L346),
[Cairo test fixture](../tests/visual/rendering/render_cases.py#L118)

The visual suite provides known scenes, screenshot checks, and native input.
The private Metacity session passed five existing checks for placement,
interaction, zoom, workarea reservation and auto-hide. The acceptance observer
saves PNGs and polls for settling every 200 ms. Sample the relevant pixels in
memory and record capture times for performance runs. Fix the benchmark’s
logging level and desktop entry sources since the acceptance harness enables
debug logging and inherits system data directories. A hardware-backed desktop
can establish timing on that desktop’s actual display path. The Linux visual
suite has a Wayland virtual pointer probe for backends that expose it.
[Visual testing guide](../tests/visual/README.md),
[Private X11 environment](../tests/visual/backends/x11/run.py#L57),
[X11 observer](../tests/visual/backends/x11/run.py#L280),
[Native input probe](../tests/visual/shared/linux/probes/input_probe.py)

## Choice of timer

| Tool | Fit for a dedicated module |
| --- | --- |
| pyperf | First candidate for repeatable synchronous component and Cairo timings. It calibrates batches, runs workers in fresh processes, performs warmups, and saves timings and metadata for later comparison. For very short calls, use its `timeit` or `bench_time_func` interface to limit per-call overhead. [Runner API](https://pyperf.readthedocs.io/en/stable/api.html), [Running a benchmark](https://pyperf.readthedocs.io/en/stable/run_benchmark.html), [Comparison commands](https://pyperf.readthedocs.io/en/stable/cli.html) |
| Standard-library `timeit` | A quick, dependency-free way to investigate a small synchronous change. It supports setup, batching and repeats. It disables cyclic garbage collection by default, so enable GC explicitly in snippets where collection is part of the workload. Its minimum-repeat guidance serves a best-case execution-time question. [Python timeit reference](https://docs.python.org/3.10/library/timeit.html) |
| pytest-benchmark | A good fit when benchmark cases need pytest fixture composition. It calibrates rounds, supports explicit per-round setup in pedantic mode, and can save JSON and compare against a previous run. Opt-in invocation would keep benchmark timings out of the normal pytest run. [Usage](https://pytest-benchmark.readthedocs.io/en/stable/usage.html), [Pedantic mode](https://pytest-benchmark.readthedocs.io/en/stable/pedantic.html) |
| Airspeed Velocity (ASV) | A candidate when the project needs results across commits, machines, or Python environments and a historical dashboard. It tracks timings, memory and arbitrary numeric metrics. Its environment and result management adds setup to a first before-and-after experiment. [ASV workflow](https://asv.readthedocs.io/en/stable/using.html), [Benchmark types](https://asv.readthedocs.io/en/stable/benchmarks.html) |

Keep pyperf as an optional developer dependency. Docking supports
Python 3.10, which can use pyperf 2.10.0. Pyperf 2.11.0 requires Python 3.11
or later. Use the same compatible pyperf version for the revisions being
compared. [Docking’s Python requirement](../pyproject.toml#L14),
[pyperf 2.10.0](https://pypi.org/project/pyperf/2.10.0/),
[pyperf 2.11.0](https://pypi.org/project/pyperf/2.11.0/)

For a native session, a scenario runner would time a specific interaction, capture its completion, and retain individual observations. Calibrated inner loops are appropriate for estimating component cost. Each pyperf value summarizes a batch, so its percentiles describe variation between batch averages. Interaction latency and frame cadence need event-level samples. [pyperf runs and values](https://pyperf.readthedocs.io/en/stable/run_benchmark.html)

## Workload and measurement boundaries

| Workload | Start and end points |
| --- | --- |
| Nonvisual component | Measure a fixed layout or search workload from invocation to result. Supply deterministic inputs and check the result outside the timer. Distinguish setup, cache hits, cache misses and I/O when they answer different questions. Start with layout driven by the hover sweep, since it shares inputs with the visual case. [Layout implementation](../docking/core/layout.py#L178), [pyperf setup examples](https://pyperf.readthedocs.io/en/stable/examples.html) |
| Software rendering | Drive the normal renderer with known geometry and real pixbufs into a Cairo image surface. Time draw alone with a preallocated target for a warm paint case. Time allocation, cache population or geometry plus paint when the named case includes that work. Check representative pixels outside the timer and keep buffer dimensions, scale, background and inputs fixed. [Cairo image surfaces](https://cairographics.org/manual/cairo-Image-Surfaces.html), [Renderer visual tests](../tests/visual/rendering/test_visual_baselines.py) |
| Native interaction | Start at synthetic input injection and stop at the first observed frame showing the expected response. A GTK-handler start is also useful and measures a shorter interval. During the active sweep, track intervals between visible changes. A fixed scene with one reproducible input path makes output validation and repetition easier. [Native input probe](../tests/visual/shared/linux/probes/input_probe.py), [GTK 3 drawing model](https://docs.gtk.org/gtk3/drawing-model.html) |
| Startup and idle | Launch a fresh Docking process with a fixed profile. Measure launch to functional readiness and, when observable, first visible dock pixels. Record profile, disk-cache state, and whether the desktop session is already initialized. After settling, measure CPU usage and memory over a fixed idle window. Visible rest and hidden auto-hide are distinct cases if both matter. [Docking development guide](DEVELOPMENT.md#running), [Python clocks](https://docs.python.org/3.10/library/time.html) |

GTK’s tick callback runs before a frame and can fire without a repaint. The draw callback and `after-paint` report work in the application’s frame clock. Multiple requests can be coalesced. These timestamps can explain delays inside GTK. Upstream GTK 3.24 Wayland estimates `GdkFrameTimings` presentation time from a frame callback timestamp plus a refresh interval and can still mark that sample complete. Carry the measurement method and backend in each result. [GTK tick callback](https://docs.gtk.org/gtk3/method.Widget.add_tick_callback.html), [GDK frame clock](https://docs.gtk.org/gdk3/class.FrameClock.html), [GDK frame timings](https://docs.gtk.org/gdk3/struct.FrameTimings.html), [GTK Wayland timestamp calculation](https://github.com/GNOME/gtk/blob/gtk-3-24/gdk/wayland/gdkwindow-wayland.c#L495-L528), [GTK Wayland completion](https://github.com/GNOME/gtk/blob/gtk-3-24/gdk/wayland/gdkwindow-wayland.c#L559-L619)

On Wayland with `wp_presentation`, feedback attaches to a specific surface
commit. It can report that commit as presented or discarded. A latency sample
needs the commit that carries the visual response and compatible clocks at both
endpoints. The protocol advertises its presentation clock independently of
input event timestamps. [Wayland presentation protocol](https://github.com/wayland-mirror/wayland-protocols/blob/main/stable/presentation-time/presentation-time.xml)

On X11 and XWayland, validate where any X Present completion sits relative to
the compositor. On Windows, DWM composition timing describes compositor
activity and needs separate evidence linking it to the dock’s update. When
per-update presentation data is unavailable, measure the first expected change
in independently captured pixels and record the capture source, cadence, and
uncertainty. [X Present protocol in NetBSD’s X.Org sources](https://raw.githubusercontent.com/NetBSD/xsrc/trunk/external/mit/xorgproto/dist/presentproto.txt),
[X.Org Composite](https://www.x.org/guide/extensions/),
[DWM timing information](https://learn.microsoft.com/en-us/windows/win32/api/dwmapi/ns-dwmapi-dwm_timing_info)

## Metrics and interpretation

- **Elapsed time and CPU time.** Use `perf_counter_ns()` for durations that include waiting and scheduling. Use `process_time_ns()` for user and kernel CPU in the measured process, or `thread_time_ns()` when diagnosing a specific thread. Account for compositor, display server, and helper process CPU separately when they are relevant. [Python clock reference](https://docs.python.org/3.10/library/time.html)
- **Memory.** Measure resident memory after settling and capture a peak during startup or a defined scenario. State whether a peak comes from the OS or periodic sampling, which can miss spikes. Linux PSS apportions shared pages. Use `tracemalloc` in a separate diagnostic run for traced Python allocations. RSS or working set captures resident native allocations too, including resident Cairo and GTK buffers in the measured process. [Process memory metrics](https://psutil.readthedocs.io/stable/#psutil.Process.memory_info), [Linux memory accounting](https://docs.kernel.org/filesystems/proc.html), [Python allocation tracing](https://docs.python.org/3/library/tracemalloc.html)
- **Idle activity.** Over a fixed observation window, report CPU milliseconds per elapsed second and relevant callback or redraw counts. Keep OS scheduler wakeups as a separate metric with a platform-native source. Linux exposes the `sched_wakeup` trace event. [GDK frame clock](https://docs.gtk.org/gdk3/class.FrameClock.html), [Linux trace events](https://docs.kernel.org/trace/events.html)
- **Tail latency and cadence.** Keep individual observations, counts, median
  and p95 of completed interactions per scenario. Record timeouts, missing
  responses, and discarded updates as outcomes with their own counts. Consider
  p99 once several independent runs provide enough observations in the upper
  tail. Report the longest visible gap and gaps over a declared budget during
  active motion. A 60 Hz output has a refresh interval of about 16.7 ms. For
  fixed refresh, record the refresh rate and how the gap budget relates to it.
  For variable refresh, record that mode and use an explicit scenario budget.
  [Wayland feedback timestamp and refresh](https://github.com/wayland-mirror/wayland-protocols/blob/main/stable/presentation-time/presentation-time.xml),
  [Repetition and measurement uncertainty](https://kar.kent.ac.uk/33611/45/p63-kaliber.pdf)

## Repeatability and CI

Start by comparing independent runs of master against itself to estimate noise
for each case. Then run both revisions on the same host with the same
benchmark code, input fixtures, Python and native libraries. Check that
`docking.__file__` resolves inside the target checkout for each run, especially
when the virtual environment has an editable install. Alternate revision order
across independent process or session runs to expose drift. Warm up explicitly
and retain fresh-start samples when startup is the question. Keep profilers,
verbose logs and heavyweight capture out of the component timer.
Record each commit, benchmark version, machine, OS, Python, GTK/Cairo, backend,
compositor, display mode, scale, theme, cache state and sampling method as
applicable. Save raw data and report absolute and relative changes and the
variation between runs. When the observed change is within baseline variation,
report the comparison as inconclusive. [pyperf system tuning](https://pyperf.readthedocs.io/en/stable/system.html),
[Rigorous Benchmarking in Reasonable Time](https://kar.kent.ac.uk/33611/45/p63-kaliber.pdf)

Keep pyperf’s JSON for component results and individual observations for native
scenarios. Group comparisons by workload, fixture and measurement method so a
change in capture setup cannot silently become a change in latency. Run
`python -m pyperf check baseline.json candidate.json` to flag unstable samples
and `python -m pyperf compare_to --table baseline.json candidate.json` to review
component timings. [pyperf comparison and stability commands](https://pyperf.readthedocs.io/en/stable/cli.html)

### Two benchmark hosts

Collect the first baseline on the primary development machine and a second
machine reached over SSH. Run the benchmark locally on each machine as an
unprivileged user, including a private X11 session for desktop scenarios. Use
the same Docking revisions, benchmark revision and seeded fixtures on both.
Record the CPU and architecture, memory, OS and library versions, and desktop
settings for each run so readers can account for differences in setup.

Repeat the baseline on each machine to establish its own noise floor. Compare
baseline and candidate runs within each host and report the per-host results
side by side. Agreement across the two hosts gives an independent check on the
direction of a change. Differences are a reason to investigate the workload
or environment on each host. [Repetition and measurement uncertainty](https://kar.kent.ac.uk/33611/45/p63-kaliber.pdf)

Use stable public labels such as `primary` and `secondary` in reports and
artifact names. Keep SSH access details in the operator’s local configuration.
Before uploading artifacts, review pyperf JSON, native observations and any
logs or captures for hostnames, account names, local paths and credentials.
Publish copies with those details removed and keep the raw samples, commit
SHAs and environment details needed to interpret the results. Pyperf can
collect the hostname and Python executable path automatically.
[pyperf metadata](https://pyperf.readthedocs.io/en/stable/api.html#metadata)

### On-demand reporting

Publish advisory results through a manually triggered GitHub Actions workflow.
Run the baseline and candidate in the same job. Include pyperf JSON with raw
samples, native observations, publishable environment metadata and a
comparison summary in the artifact. Report hosted runs as their own
environment. Keep the same benchmark invocation available locally. Use
separate baselines for each backend. A controlled machine can support a
blocking threshold once repeated baselines establish the noise floor and the
project identifies a meaningful regression budget. Native performance claims
should name the session and hardware measured.
[Manual GitHub Actions runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow),
[Workflow artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts),
[GitHub-hosted runner model](https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/choose-the-runner-for-a-job),
[Docking visual test matrix](../tests/visual/README.md),
[Benchmarking uncertainty](https://kar.kent.ac.uk/33611/45/p63-kaliber.pdf)

## Case study from the live-preview branch

The local comparison point is master at
`013d1fc891a4bb91990a082c8df11b62caa80177` and `perf/live-preview` at
`f2f6665beee6f36431c7980108da7812274b4a91`. Compare these source trees using the
same harness first to measure the combined change. Then run candidate diffs
independently against the same baseline to attribute improvements. The branch
changes hover animation behavior, so validate the expected response and
settled state alongside the timings.
[Live-preview commit](https://github.com/edumucelli/docking/commit/f2f6665beee6f36431c7980108da7812274b4a91),
[Renderer changes](https://github.com/edumucelli/docking/blob/f2f6665beee6f36431c7980108da7812274b4a91/docking/ui/renderer.py#L1375)

Use real GdkPixbuf inputs to exercise the branch’s icon cache fast path. Use
changing cursor positions and stable item order to exercise its hover-only
path. The legacy renderer benchmark uses fake pixbufs, preset frames and the
default `RenderState.cursor_main` value.
[Legacy runner](../tools/benchmark.py#L270),
[Renderer state](../docking/ui/renderer.py#L232),
[Branch icon cache](https://github.com/edumucelli/docking/blob/f2f6665beee6f36431c7980108da7812274b4a91/docking/ui/renderer.py#L249),
[Branch hover-only condition](https://github.com/edumucelli/docking/blob/f2f6665beee6f36431c7980108da7812274b4a91/docking/ui/renderer.py#L959)

The website guest build applies eight Docking patches to the released v2.35.0
ARM64 package and also patches its compositor. Browser-visible timing
includes guest rendering, transport and browser delivery.
[Guest build script](https://github.com/edumucelli/docking/blob/f2f6665beee6f36431c7980108da7812274b4a91/website/live/build-image.sh),
[Preview runtime](https://github.com/edumucelli/docking/blob/f2f6665beee6f36431c7980108da7812274b4a91/website/live/README.md)

The branch’s shelf-draw experiment reported a host CPU median of 0.564 ms before and 0.539 ms after, with identical pixels in its software rendering cases. Browser-visible pauses were similar or longer in its trials. This is evidence from the preview investigation. A native Docking hover sweep would need its own measurements. [Shelf-draw experiment](https://github.com/edumucelli/docking/blob/f2f6665beee6f36431c7980108da7812274b4a91/docs/LIVE_DEMO_LATENCY_RESEARCH.md#avoiding-unused-work-during-shelf-draws)
