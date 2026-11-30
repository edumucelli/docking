# Paired benchmark experiment

Host **primary**, topic **search**. Baseline `e8c2cd67f56371786091e69683c525c574332d26` and candidate `9f9f2669047f66a751dbf78c099e4f581557c2e6`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -150.2, -118.9 | -134.6 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -153.7, -128.9 | -141.3 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | -177.5, -107.9 | -142.7 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | -183.1, -107.8 | -145.5 |
| native | search.first_use | busy | palette_focused | ms | 7.104, 5.61 | 6.357 |
| native | search.first_use | busy | query_to_results_pixels | ms | 3.647, -9.212 | -2.783 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | 9.959, -12.19 | -1.116 |
| native | search.first_use | small | palette_focused | ms | 6.48, 1.076 | 3.778 |
| native | search.first_use | small | query_to_results_pixels | ms | -16.98, -8.867 | -12.92 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -6.816, -8.369 | -7.592 |
| native | search.query | busy | gtk_results_drawn | ms | 0.8863, -3.797 | -1.455 |
| native | search.query | small | gtk_results_drawn | ms | -4.075, -0.9945 | -2.535 |
