# Paired benchmark experiment

Host **third**, topic **search**. Baseline `e8c2cd67f56371786091e69683c525c574332d26` and candidate `9f9f2669047f66a751dbf78c099e4f581557c2e6`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | 28.58, -119.8 | -45.6 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | 25.86, -139.5 | -56.84 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 5.456, -86.77 | -40.66 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 5.529, -104.7 | -49.57 |
| native | search.first_use | busy | palette_focused | ms | 6.63, -0.6346 | 2.998 |
| native | search.first_use | busy | query_to_results_pixels | ms | 14.15, -1.526 | 6.312 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | 10.11, -10.52 | -0.2033 |
| native | search.first_use | small | palette_focused | ms | -0.1213, -2.706 | -1.413 |
| native | search.first_use | small | query_to_results_pixels | ms | 18.86, -9.931 | 4.466 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | 17.95, -18.41 | -0.2319 |
| native | search.query | busy | gtk_results_drawn | ms | 2.592, 11.82 | 7.208 |
| native | search.query | small | gtk_results_drawn | ms | -8.549, 8.935 | 0.193 |
