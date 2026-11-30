# Paired benchmark experiment

Host **third**, topic **search**. Baseline `4f152cfb2783d1346af8953c45c3edd374d866f1` and candidate `4f152cfb2783d1346af8953c45c3edd374d866f1`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -82.34, -22.28, -260.3, 19.09 | -52.31 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -83.29, -15.15, -287.1, 16.45 | -49.22 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 86.62, -146.4, 32.75, -9.293 | 11.73 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 97.48, -162.4, 24.06, -2.996 | 10.53 |
| native | search.broad | busy | first_results_pixels | ms | -3.389, 11.73, 14.57, -8.531 | 4.171 |
| native | search.broad | busy | last_key_to_final_paint | ms | -1.985, -3.199, -12.88, -7.578 | -5.388 |
| native | search.broad | busy | rows_constructed | rows | 0, 0, 0, 0 | 0 |
| native | search.broad | busy | total_gtk_update | ms | 5.037, -3.6, -12.33, 0.07775 | -1.761 |
| native | search.broad | small | first_results_pixels | ms | -9.294, -6.387, -5.131, -6.218 | -6.303 |
| native | search.broad | small | last_key_to_final_paint | ms | 2.173, -25.95, -2.866, -6.733 | -4.799 |
| native | search.broad | small | rows_constructed | rows | 0, 0, 0, 0 | 0 |
| native | search.broad | small | total_gtk_update | ms | 1.872, -9.045, 2.994, -4.789 | -1.458 |
| native | search.first_use | busy | palette_focused | ms | 2.476, -4.573, -7.711, -0.07831 | -2.326 |
| native | search.first_use | busy | query_to_results_pixels | ms | 2.182, -13.81, 27.45, -6.707 | -2.262 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | 4.656, -14.89, 11.81, -4.291 | 0.1828 |
| native | search.first_use | small | palette_focused | ms | -8.029, 0.2013, 0.4509, -8.807 | -3.914 |
| native | search.first_use | small | query_to_results_pixels | ms | -4.134, -18.6, -13.33, -0.03922 | -8.734 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -3.901, -19.82, -13.19, -11.32 | -12.25 |
| native | search.query | busy | gtk_results_drawn | ms | 16.02, -7.693, 13.86, 6.596 | 10.23 |
| native | search.query | small | gtk_results_drawn | ms | 6.113, 11.73, -0.2304, -11.73 | 2.941 |
