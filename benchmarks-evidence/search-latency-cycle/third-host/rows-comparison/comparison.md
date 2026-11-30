# Paired benchmark experiment

Host **third**, topic **search**. Baseline `4f152cfb2783d1346af8953c45c3edd374d866f1` and candidate `dc627495cc78f4c0008a9d3ab0496c22d604cad0`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -12.34, 6.829, -21.25, -94.81 | -16.79 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -17.56, 1.106, -18.56, -103.8 | -18.06 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 15.52, 13.44, 35.04, -15.63 | 14.48 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 16.15, 13.58, 35.43, -15.43 | 14.86 |
| native | search.broad | busy | first_results_pixels | ms | -8.754, 0.09871, -7.655, -1.754 | -4.705 |
| native | search.broad | busy | last_key_to_final_paint | ms | -107.6, -103.6, -92.77, -97.47 | -100.5 |
| native | search.broad | busy | rows_constructed | rows | -144, -144, -144, -144 | -144 |
| native | search.broad | busy | total_gtk_update | ms | -81, -77.12, -70.65, -78.26 | -77.69 |
| native | search.broad | small | first_results_pixels | ms | 5.958, 3.958, -12.4, 16.17 | 4.958 |
| native | search.broad | small | last_key_to_final_paint | ms | -24.43, -23.04, -16.08, -18.5 | -20.77 |
| native | search.broad | small | rows_constructed | rows | -20, -20, -20, -20 | -20 |
| native | search.broad | small | total_gtk_update | ms | -16.71, -15.17, -12.4, -12.61 | -13.89 |
| native | search.first_use | busy | palette_focused | ms | -2.131, -0.2533, 1.203, -4.474 | -1.192 |
| native | search.first_use | busy | query_to_results_pixels | ms | -1.047, -10.69, 14.89, -21.65 | -5.87 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -3.891, -14.22, 14.9, -24.99 | -9.055 |
| native | search.first_use | small | palette_focused | ms | 4.099, -7.769, -7.096, 5.886 | -1.498 |
| native | search.first_use | small | query_to_results_pixels | ms | 16.7, 12.31, 4.021, -11.16 | 8.165 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | 16.17, 2.638, -1.847, -3.997 | 0.3953 |
| native | search.query | busy | gtk_results_drawn | ms | -18.07, -10.2, -4.292, -24.87 | -14.14 |
| native | search.query | small | gtk_results_drawn | ms | -0.7488, -2.764, 9.507, 8.563 | 3.907 |
