# Third-host Global Search measurements

The third machine runs Ubuntu 26.04 LTS with a Wayland login session, Python
3.14.4 and an Intel Core i7-5600U with four logical CPUs. Search used the same
private Xvfb and Metacity measurement path as primary and secondary. Metacity
3.58.1, GLib schemas and Python dependencies were supplied by a private staging
directory and virtual environment.

The pinned benchmark CLI accepts `ci` as an input label. These public copies
use `third` for the same machine. The export preserves all measurements,
revision pins, trial counts, and execution order. Search event clocks use
nanoseconds relative to the first event in each trace.

## Row reuse

Four same-revision pairs and four row-reuse pairs used the broad X11 search
fixture. An additional two pairs compared the exact uninstrumented runtime.
The table shows third-host medians and the largest absolute same-revision
change, using the same units and decision rules as the earlier runs.

| Busy broad-query metric | Before → after | Paired change | Largest control change |
| --- | ---: | ---: | ---: |
| Time in GTK snapshot updates | 103.87 → 26.75 ms | -77.69 ms (-74.79%) | 12.33 ms |
| Last key to final palette paint | 423.77 → 318.20 ms | -100.53 ms | 12.88 ms |
| First matching result pixels | 268.06 → 262.80 ms | -4.70 ms | 14.57 ms |
| Result rows constructed | 156 → 12 | -144 | 0 |

GTK-update pair changes were -81.00, -77.12, -70.65, -78.26 ms. Their median
was -75.82 ms with baseline first and -77.69 ms
with candidate first.

The exact-runtime busy first-result guard changed by +14.15, -1.53 ms
across its two pairs. Warm GTK result drawing changed by +2.59, +11.82 ms.

[Broad controls](rows-control/comparison.md) · [Broad comparison](rows-comparison/comparison.md) · [Exact runtime guards](rows-uninstrumented/comparison.md)
