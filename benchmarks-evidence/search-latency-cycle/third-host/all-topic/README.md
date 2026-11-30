# Third-host all-topic smoke

The pinned `6544fed7` smoke used the same source and harness revisions
as the prior merged-tooling smoke. It ran one trial per native profile
using a private Xvfb session with Metacity, plus all pyperf components.

All 26 component benchmarks and 631 native observations completed. The original
smoke collected 728 native observations. Both covered the same workload,
profile, metric, and unit combinations. Sample counts vary in timed capture
loops. The initial setup needed pytest in the private virtual environment for
the recent-files test fixture used by the component benchmark.

[Manifest](manifest.json) · [Native observations](native.json) · [Component samples](components.json)
