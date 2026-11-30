# Paired benchmark experiment

Host **secondary**, topic **search**. Baseline `4f152cfb2783d1346af8953c45c3edd374d866f1` and candidate `4f152cfb2783d1346af8953c45c3edd374d866f1`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -16.9, 112, 3.726, -23.45 | -6.585 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | 0.03333, 106.5, 22.48, -25.26 | 11.26 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 31.27, 30.41, 27.94, 20.59 | 29.18 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 3.845, 47, 19.05, 21.92 | 20.49 |
| native | search.broad | busy | first_results_pixels | ms | 2.979, -5.23, 7.342, 11.33 | 5.16 |
| native | search.broad | busy | last_key_to_final_paint | ms | -9.311, 19.51, 5.219, 0.4605 | 2.84 |
| native | search.broad | busy | rows_constructed | rows | 0, 0, 0, 0 | 0 |
| native | search.broad | busy | total_gtk_update | ms | 4.577, 5.121, 2.135, -1.849 | 3.356 |
| native | search.broad | small | first_results_pixels | ms | -5.01, 12.93, -3.539, 1.321 | -1.109 |
| native | search.broad | small | last_key_to_final_paint | ms | 4.225, 33, -20.02, 22.39 | 13.31 |
| native | search.broad | small | rows_constructed | rows | 0, 0, 0, 0 | 0 |
| native | search.broad | small | total_gtk_update | ms | -11.2, 15.46, -7.359, 2.903 | -2.228 |
| native | search.first_use | busy | palette_focused | ms | 6.561, -4.245, 0.02191, 3.941 | 1.981 |
| native | search.first_use | busy | query_to_results_pixels | ms | 2.034, 8.562, -10.62, 8.368 | 5.201 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | 8.811, 5.817, -11.87, 10.37 | 7.314 |
| native | search.first_use | small | palette_focused | ms | 1.715, -5.253, -5.093, -0.2729 | -2.683 |
| native | search.first_use | small | query_to_results_pixels | ms | 8.417, 29.85, -5.443, 5.487 | 6.952 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | 15.43, 22.49, -7.788, 7.971 | 11.7 |
| native | search.query | busy | gtk_results_drawn | ms | 1.481, -5.756, 4.532, 38.04 | 3.006 |
| native | search.query | small | gtk_results_drawn | ms | 32.29, -0.3468, -7.567, 52.4 | 15.97 |
