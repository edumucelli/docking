# Paired benchmark experiment

Host **secondary**, topic **search**. Baseline `e8c2cd67f56371786091e69683c525c574332d26` and candidate `9f9f2669047f66a751dbf78c099e4f581557c2e6`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -30.58, 44.81 | 7.119 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -14.77, 33.43 | 9.331 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 19.51, 32.16 | 25.83 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 12.05, 34.08 | 23.06 |
| native | search.first_use | busy | palette_focused | ms | 3.918, 0.2837 | 2.101 |
| native | search.first_use | busy | query_to_results_pixels | ms | 7.603, 8.054 | 7.828 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | 9.039, 8.949 | 8.994 |
| native | search.first_use | small | palette_focused | ms | 4.833, 16.35 | 10.59 |
| native | search.first_use | small | query_to_results_pixels | ms | 6.495, -14.55 | -4.03 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | 2.953, 6.549 | 4.751 |
| native | search.query | busy | gtk_results_drawn | ms | 11.1, -55.28 | -22.09 |
| native | search.query | small | gtk_results_drawn | ms | -2.57, 0.458 | -1.056 |
