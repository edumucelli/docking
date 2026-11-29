# Docking performance project

The benchmark tooling merged to `master` as `6544fed7`. The merged checkout
passed the all-topic smoke run with 26 component benchmarks and 728 native
observations. Each runtime candidate has its own paired, same-host evidence
and behavior checks.
[PR #591](https://github.com/edumucelli/docking/pull/591) ·
[Merged tooling smoke run](tooling-master-smoke/manifest.json)

- [Startup and first-use Search](startup/README.md)
- [Desktop candidate experiments](desktop/README.md)
- [Verification on merged master commits](production/README.md)
- [Wayland baseline](wayland/README.md)
- [Browser preview baseline](browser/README.md)
- [Additional benchmark tooling for X11, Sway, and the browser](https://github.com/edumucelli/docking/pull/597)

The expanded tooling passed smoke runs in [X11](expansion-smoke/x11/native.json),
[Sway](expansion-smoke/sway/native.json), and [Chrome](expansion-smoke/browser/browser.json).

Each JSON manifest pins the Docking and harness revisions.
[Published X11 measuring harness](https://github.com/edumucelli/docking/tree/41f212b9/tools/benchmarks)

The host labels identify independent reference machines. The data reports
each machine's comparisons separately.
