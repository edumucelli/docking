# Paired benchmark experiment

Host **secondary**, topic **search**. Baseline `4f152cfb2783d1346af8953c45c3edd374d866f1` and candidate `dc627495cc78f4c0008a9d3ab0496c22d604cad0`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -25.04, 49.65, -8.693, -5.475 | -7.084 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -24.6, 44.36, 17.14, -37.82 | -3.728 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 33.97, 22.55, 87.89, 46.39 | 40.18 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 39.36, 1.677, 77.96, 19.45 | 29.4 |
| native | search.broad | busy | first_results_pixels | ms | -1.795, -14.62, 9.244, -27.67 | -8.207 |
| native | search.broad | busy | last_key_to_final_paint | ms | -98.2, -108.9, -68.35, -125.4 | -103.5 |
| native | search.broad | busy | rows_constructed | rows | -144, -144, -144, -144 | -144 |
| native | search.broad | busy | total_gtk_update | ms | -86.59, -82.89, -78.08, -96.95 | -84.74 |
| native | search.broad | small | first_results_pixels | ms | 0.007254, 9.661, 9.839, -3.217 | 4.834 |
| native | search.broad | small | last_key_to_final_paint | ms | -12.81, -2.918, -9.934, -10.9 | -10.41 |
| native | search.broad | small | rows_constructed | rows | -20, -20, -20, -20 | -20 |
| native | search.broad | small | total_gtk_update | ms | -10.61, -13.26, -14.2, -15.15 | -13.73 |
| native | search.first_use | busy | palette_focused | ms | -3.881, 4.472, -6.499, 0.783 | -1.549 |
| native | search.first_use | busy | query_to_results_pixels | ms | -3.592, 7.817, -13.21, 9.459 | 2.113 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -4.818, 15.97, -21.89, 12.63 | 3.906 |
| native | search.first_use | small | palette_focused | ms | 2.919, 10.92, -2.791, -2.985 | 0.064 |
| native | search.first_use | small | query_to_results_pixels | ms | -8.893, -0.2099, 3.124, 3.375 | 1.457 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -12.36, 13.42, 5.597, 8.868 | 7.233 |
| native | search.query | busy | gtk_results_drawn | ms | -2.126, 24.92, 18.94, -9.731 | 8.409 |
| native | search.query | small | gtk_results_drawn | ms | 0.3333, 4.009, -9.303, 0.757 | 0.5452 |
