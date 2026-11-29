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
