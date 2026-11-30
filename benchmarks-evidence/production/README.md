# Production verification

These checks use exact commits merged to `master`. Each reference host runs
its own baseline and alternates the order of baseline and merged revision.

## Cached warm folder listings

The merge commit `c2898835` has the same tree as the measured PR revision.
Both hosts completed two fresh component benchmark pairs against `6544fed7`
using harness `e0eb0458`.

| 256-entry workload | Primary median paired change | Secondary median paired change |
| --- | ---: | ---: |
| Warm cached listing | −45.1% (−87.1 µs) | −56.3% (−160.4 µs) |
| Cold enumeration | +2.8% (+0.29 ms) | −8.4% (−1.37 ms) |

[Merged PR #595](https://github.com/edumucelli/docking/pull/595) ·
[Primary comparison](595/primary/comparison.md) ·
[Secondary comparison](595/secondary/comparison.md)

## Rich tooltip bursts

Both hosts completed two fresh X11 popup pairs on the merge commit `53b30023`
against its parent `c2898835` using harness `e0eb0458`. The merge has the same
tree as the final tested pull request head.

| Busy rich-tooltip burst | Primary median paired change | Secondary median paired change |
| --- | ---: | ---: |
| GTK dispatch | −0.81 ms | −1.16 ms |
| Time to latest tooltip draw | −0.54 ms | −1.22 ms |
| Widgets built per burst | 8 → 1 | 8 → 1 |

[Merged PR #592](https://github.com/edumucelli/docking/pull/592) ·
[Primary comparison](592/primary/comparison.md) ·
[Secondary comparison](592/secondary/comparison.md)

## Legacy X11 tray-owner lookup

Both hosts completed two fresh native applet pairs on merged `8604b80e`
against its parent `53b30023` using harness `e0eb0458`. The merged tree
matches the final tested pull request head.

| Busy lookup | Primary | Secondary |
| --- | ---: | ---: |
| Median before and after | 5.39 → 0.22 ms | 5.65 → 0.24 ms |
| Median paired change | −5.17 ms | −5.41 ms |

[Merged PR #596](https://github.com/edumucelli/docking/pull/596) ·
[Primary comparison](596/primary/comparison.md) ·
[Secondary comparison](596/secondary/comparison.md)

## Expanded benchmark tooling

The final tooling merge `502949c9` has the same tree as its tested PR head.
Its primary X11 smoke completed 26 component cases and 727 native observations
across 39 native workloads, including X11 first-use Global Search. The
secondary Sway smoke completed two trials with ten observations. The separate
Chrome smoke completed one trial per preview mode against guest revision
`f2f6665b` and recorded all four guest asset hashes. Every smoke report pins
`502949c9` as its harness revision.

[Merged PR #597](https://github.com/edumucelli/docking/pull/597) ·
[X11 smoke](597/x11/native.json) ·
[Sway smoke](597/sway/native.json) ·
[Browser smoke](597/browser/browser.json)

## CI on merged commits

The benchmark tooling commit `6544fed7` passed its complete push CI after
a targeted Windows rerun. The first attempt lost track of the dock window
during a test screenshot after the keyboard input check verified the expected
text. The retry passed on the same commit.
[Tooling push CI](https://github.com/edumucelli/docking/actions/runs/46278189977) ·
[Passing Windows job](https://github.com/edumucelli/docking/actions/runs/46278189977/job/141439409574)

The folder commit `c2898835` passed its complete push CI and native visual
workflow. The older Windows rerun canceled the active folder Windows job
through the shared `master` concurrency group. Rerunning the jobs sequentially
restored both Windows checks. The folder build's Cinnamon visual retry also
passed on the same commit after an initial hover preview timeout.
[Folder push CI](https://github.com/edumucelli/docking/actions/runs/46289802891) ·
[Folder native visuals](https://github.com/edumucelli/docking/actions/runs/46289802758)

The tooltip commit `53b30023` passed its regular push CI and Security on
the first attempt. Its native visual workflow passed after a targeted
Cinnamon retry. The first Cinnamon attempt timed out waiting for the same
hover preview seen in the earlier folder run. The case passed in 16 pinned
local container runs, including eight with a one-CPU limit. The hosted retry
passed on the same commit.
[Tooltip push CI](https://github.com/edumucelli/docking/actions/runs/46300674809) ·
[Tooltip native visuals](https://github.com/edumucelli/docking/actions/runs/46300674717)

The tray commit `8604b80e` passed all push workflows on the first attempt,
including the full native visual matrix.
[Tray push CI](https://github.com/edumucelli/docking/actions/runs/46308136696) ·
[Tray Security](https://github.com/edumucelli/docking/actions/runs/46308136644) ·
[Tray native visuals](https://github.com/edumucelli/docking/actions/runs/46308136661)

The final tooling commit `502949c9` passed all push workflows on the first
attempt, including Windows input, the full native visual matrix, and Security.
[Final push CI](https://github.com/edumucelli/docking/actions/runs/46313660058) ·
[Final Security](https://github.com/edumucelli/docking/actions/runs/46313659980) ·
[Final native visuals](https://github.com/edumucelli/docking/actions/runs/46313660030)

The hover commit `e8c2cd67` passed push CI, native visuals, and Security.
The FreeBSD lane passed on retry after the first run timed out downloading
LLVM before Docking tests began. [Hover improvement](../hover-coalescing-cycle/README.md) ·
[PR #600](https://github.com/edumucelli/docking/pull/600) ·
[Push CI](https://github.com/edumucelli/docking/actions/runs/46418618281) ·
[Native visuals](https://github.com/edumucelli/docking/actions/runs/46418617623) ·
[Security](https://github.com/edumucelli/docking/actions/runs/46418617656)

The Search commit `c3dcb25f` passed push CI and Security on the first
attempt. Native visuals passed after retrying two jobs on the same commit.
Cinnamon's preview wait passed in two local runs on each revision and on
hosted retry. Treeland's first artifact recorded three passing scenarios
before GitHub marked the job cancelled. A scheduled run had entered the
shared master concurrency group. Both jobs passed on attempt two.
[Search improvement on three hosts](../search-latency-cycle/README.md) ·
[PR #601](https://github.com/edumucelli/docking/pull/601) ·
[Push CI](https://github.com/edumucelli/docking/actions/runs/46445699156) ·
[Native visuals](https://github.com/edumucelli/docking/actions/runs/46445699061/attempts/2) ·
[Security](https://github.com/edumucelli/docking/actions/runs/46445699065)

The Wayland preview commit `92df2017` passed push CI, native desktop visuals,
and Security on their first attempts. Its exact-merge Sway smoke rendered
real thumbnails for both one- and four-window fixtures. The pre-merge Windows
11 input job needed one retry after MSYS2's package-cache command exited with
status 127 before Docking started. The retry passed on the same PR head.
[Wayland preview experiment](../async-window-preview-cycle/README.md) ·
[PR #605](https://github.com/edumucelli/docking/pull/605) ·
[Push CI](https://github.com/edumucelli/docking/actions/runs/46507349933) ·
[Native visuals](https://github.com/edumucelli/docking/actions/runs/46507349705) ·
[Security](https://github.com/edumucelli/docking/actions/runs/46507349782) ·
[Passing PR Windows retry](https://github.com/edumucelli/docking/actions/runs/46498719264/job/142153903955)
