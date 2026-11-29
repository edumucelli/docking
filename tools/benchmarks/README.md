# Docking benchmarks

Run from the source checkout that holds the benchmark suite. Set up the
[development environment](../../docs/DEVELOPMENT.md#source-setup) with system
GTK 3, Cairo and the dev extra, then install the pinned pyperf version.

```sh
.venv/bin/python -m pip install -r tools/benchmarks/requirements.txt
.venv/bin/python -m tools.benchmarks run --host primary --quick \
  --output artifacts/benchmarks/smoke
```

The desktop workloads need Linux, Xvfb, Metacity, D-Bus, Wnck GI bindings,
XTest and psutil. The runner starts the desktop services in a private session.
Use `--suite components` for a display-free run or `--suite native` for just the
desktop scenarios. `--quick` exercises the cases with a single sample or
trial. Use regular runs for comparisons.

Use a clean checkout or worktree for each Docking revision. Keep both runs
on the same machine and launch them from the same benchmark checkout.

```sh
.venv/bin/python -m tools.benchmarks run --host primary \
  --target /path/to/baseline --output artifacts/benchmarks/baseline
.venv/bin/python -m tools.benchmarks run --host primary \
  --target /path/to/candidate --output artifacts/benchmarks/candidate
.venv/bin/python -m tools.benchmarks compare \
  artifacts/benchmarks/baseline artifacts/benchmarks/candidate
```

Use a new output directory for each run. Pass `--baseline-repeat` to compare
against a second run of the baseline and report the observed shift. Repeat the
candidate comparison with the run order reversed. Repeat the procedure on the
second machine using `--host secondary` and keep the two comparisons separate.
The on-demand **Benchmarks** workflow runs the baseline, candidate and baseline
repeat on a hosted runner and publishes the results as an artifact. Set its
`topic` input for a focused report or leave it at `all` for the full suite.

## Focused experiments

Use `--topic` to run just the workloads relevant to a change. Use `experiment`
to start a fresh run for each side of a pair and alternate the order of the
pairs. Omit `--candidate` to run a same-revision control.

```sh
.venv/bin/python -m tools.benchmarks experiment --topic hover --host primary \
  --baseline /path/to/baseline --output artifacts/benchmarks/hover-control
.venv/bin/python -m tools.benchmarks experiment --topic hover --host primary \
  --baseline /path/to/baseline --candidate /path/to/candidate \
  --output artifacts/benchmarks/hover-candidate
```

The run order and revisions are in `experiment.json`. `pairs.json` and
`comparison.md` show each pair's delta. The original samples remain in the
pair directories. Repeat on the secondary host with its own output directory.
Use `python -m pyperf check path/to/components.json` to inspect component
stability and evaluate paired changes separately for each host.
The `startup` and `idle` topics run native cases only. The focused idle run
uses 10-second observation windows and one idle observation per fresh session
and profile when running in pairs.

Startup reports fresh processes with Search enabled and disabled. The enabled
case also sends the real X11 shortcut, waits for keyboard focus, types a
seeded query, and checks the first visible result pixels. The report includes
shortcut-to-focus, query-to-results, and the combined first-use time.

Use `--idle-seconds 65` on the `idle` topic to follow activity through a full
minute. An explicit duration records one observation per mode and profile
in each fresh session. The `applets` topic also measures the lookup of the
legacy tray owner in a private X11 session.

`manifest.json` identifies the revisions and host. `components.json` contains
pyperf samples with public metadata. `native.json` contains individual
desktop observations, timeouts and the capture environment. Native sampling
records elapsed time in the isolated X11 session. Metrics prefixed with `gtk_`
measure stages inside the GTK fixture. A native run with incomplete observations
returns a failure status and retains the collected samples.
Its paired native deltas stay unavailable whenever a native run is incomplete.

Idle reports include XDamage notifications for the dock window, which can count
damage from redraws that leave the captured pixels unchanged. The stepped hover
sweep records gaps over its 33 ms budget. The continuous sweep feeds 60 Hz
pointer motion from a separate XTest process and records actual input times and
tracked icon bounds relative to sweep start in `native.json`. It reports gaps
during motion and settling after the final input separately. Missing icon
detections invalidate the timing from that trial and keep its trace available.

See the [performance workflow](../../docs/PERFORMANCE_WORKFLOW.md) for taking an
experiment through to a PR and the [research note](../../docs/BENCHMARKING_RESEARCH.md)
for measurement boundaries and public reporting.

## Sway

Use Sway, Grim, the GTK Layer Shell GI bindings, and the `wayland` Python
extra for the headless Wayland pilot. It uses a private D-Bus session, Sway's
headless output, and the visual harness's virtual pointer. Compare Sway
runs on the same machine and compositor version. The experiment records
first dock pixels, D-Bus readiness, pointer-to-observed zoom, and visible idle.

```sh
.venv/bin/python -m tools.benchmarks.wayland --host secondary \
  --target /path/to/docking --trials 6 --idle-seconds 5 \
  --output artifacts/benchmarks/sway
```

## Browser preview

Supply a checkout that includes the live website preview. Build the site with
the same guest image and snapshot sidecars for every comparison. The script
uses the checkout's Playwright browser and Range-enabled local server. It
alternates fresh browser contexts with motion enabled and reduced motion,
then measures first framebuffer pixels, observed hover response, and reset.
Set `CHROME_PATH` to use an installed Chromium binary. The result records the
actual browser version and SHA-256 hashes for the guest image and sidecars.

```sh
DOCKING_LIVE_DEMO_IMAGE=/path/to/demo.erofs npm --prefix /path/to/preview/website run build
node tools/benchmarks/browser.mjs --host primary --target /path/to/preview \
  --output artifacts/benchmarks/browser
```
