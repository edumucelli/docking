# Paired benchmark experiment

Host **primary**, topic **search**. Baseline `4f152cfb2783d1346af8953c45c3edd374d866f1` and candidate `4f152cfb2783d1346af8953c45c3edd374d866f1`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -23.65, 18.58, -27.47, 84.29 | -2.539 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -23.75, 2.671, -22.52, 76.01 | -9.927 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 38.09, 62.79, 33.88, 20.97 | 35.99 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 40.3, 53.71, 47.22, 9.716 | 43.76 |
| native | search.broad | busy | first_results_pixels | ms | -5.607, 1.693, -16.59, -6.424 | -6.016 |
| native | search.broad | busy | last_key_to_final_paint | ms | -7.632, 14.99, 9.431, -3.415 | 3.008 |
| native | search.broad | busy | rows_constructed | rows | 0, 0, 0, 0 | 0 |
| native | search.broad | busy | total_gtk_update | ms | -0.9298, 3.492, 3.646, 2.967 | 3.229 |
| native | search.broad | small | first_results_pixels | ms | 6.421, 10.42, 15.19, 1.664 | 8.419 |
| native | search.broad | small | last_key_to_final_paint | ms | 1.978, 0.8888, 29.07, -11.48 | 1.434 |
| native | search.broad | small | rows_constructed | rows | 0, 0, 0, 0 | 0 |
| native | search.broad | small | total_gtk_update | ms | -3.415, 1.718, 10.06, -4.782 | -0.8485 |
| native | search.first_use | busy | palette_focused | ms | -6.163, 4.711, -5.021, -7.598 | -5.592 |
| native | search.first_use | busy | query_to_results_pixels | ms | 5.401, -5.758, 23.02, -2.491 | 1.455 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -2.791, -4.251, 22.91, -6.452 | -3.521 |
| native | search.first_use | small | palette_focused | ms | -5.099, -10.27, 1.544, -0.6692 | -2.884 |
| native | search.first_use | small | query_to_results_pixels | ms | 0.009215, 13.26, -11.95, -8.385 | -4.188 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | 3.074, 6.721, -14.56, -2.849 | 0.1121 |
| native | search.query | busy | gtk_results_drawn | ms | -2.055, 28.89, 1.796, -9.066 | -0.1295 |
| native | search.query | small | gtk_results_drawn | ms | 1.116, -1.417, 5.747, 3.871 | 2.493 |
