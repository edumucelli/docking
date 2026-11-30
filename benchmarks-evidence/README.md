# Docking performance project

The benchmark tooling merged to `master` as `6544fed7`. The merged checkout
passed the all-topic smoke run with 26 component benchmarks and 728 native
observations. Each runtime candidate has its own paired, same-host evidence
and behavior checks.
[PR #591](https://github.com/edumucelli/docking/pull/591) ·
[Merged tooling smoke run](tooling-master-smoke/manifest.json)

- [Startup and first-use Search](startup/README.md)
- [Startup cycle 2 on both X11 reference hosts](startup-cycle-2/README.md)
- [Startup and dock-model construction on both X11 reference hosts](startup-model-cycle/README.md)
- [Global Search typing latency and GTK result row reuse](search-latency-cycle/README.md)
- [Third-host replications on Ubuntu 26.04](search-latency-cycle/third-host/README.md)
- [Native window preview latency on both X11 reference hosts](native-preview-cycle/README.md)
- [Asynchronous window preview latency on Sway and Phoc](async-window-preview-cycle/README.md)
- [Continuous hover on both X11 reference hosts](continuous-hover-cycle/README.md)
- [First hover motion with coalesced redraws](hover-coalescing-cycle/README.md)
- [Desktop candidate experiments](desktop/README.md)
- [Corrected three-host folder-stack opening baseline](folder-stack-cycle/README.md)
- [Verification on merged master commits](production/README.md)
- [Wayland baseline](wayland/README.md)
- [Browser preview baseline](browser/README.md)
- [Merged benchmark tooling for X11, Sway, and the browser](https://github.com/edumucelli/docking/pull/597)

The expanded tooling passed smoke runs on `master` in [X11](production/597/x11/native.json),
[Sway](production/597/sway/native.json), and [Chrome](production/597/browser/browser.json).

Each JSON manifest pins the Docking and harness revisions.
[Published X11 measuring harness](https://github.com/edumucelli/docking/tree/41f212b9/tools/benchmarks)

The host labels identify independent reference machines. The data reports
each machine's comparisons separately.
