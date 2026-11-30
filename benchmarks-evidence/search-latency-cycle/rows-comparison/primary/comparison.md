# Paired benchmark experiment

Host **primary**, topic **search**. Baseline `4f152cfb2783d1346af8953c45c3edd374d866f1` and candidate `dc627495cc78f4c0008a9d3ab0496c22d604cad0`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | 103.5, -75.59, -141.2, 41.95 | -16.82 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | 112.4, -68.43, -148.6, 47.6 | -10.41 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 9.351, 45.13, 65.24, 0.04208 | 27.24 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 6.329, 45.75, 99.43, -9.075 | 26.04 |
| native | search.broad | busy | first_results_pixels | ms | -34.62, 0.2657, -27.44, -0.3252 | -13.88 |
| native | search.broad | busy | last_key_to_final_paint | ms | -119.8, -99.13, -163.6, -109.4 | -114.6 |
| native | search.broad | busy | rows_constructed | rows | -144, -144, -144, -144 | -144 |
| native | search.broad | busy | total_gtk_update | ms | -86.72, -75.17, -108.9, -82.25 | -84.49 |
| native | search.broad | small | first_results_pixels | ms | -0.3676, 3.779, 11.52, 15.79 | 7.65 |
| native | search.broad | small | last_key_to_final_paint | ms | -5.736, -0.2648, -6.427, 19.74 | -3 |
| native | search.broad | small | rows_constructed | rows | -20, -20, -20, -20 | -20 |
| native | search.broad | small | total_gtk_update | ms | -6.723, -7.825, -9.521, -1.87 | -7.274 |
| native | search.first_use | busy | palette_focused | ms | -6.733, -5.478, -1.348, 0.04499 | -3.413 |
| native | search.first_use | busy | query_to_results_pixels | ms | -3.863, -15.9, -24.3, -1.204 | -9.88 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -6.898, -23.93, -24.44, -6.6 | -15.41 |
| native | search.first_use | small | palette_focused | ms | -0.5696, 0.4022, 8.048, 5.285 | 2.844 |
| native | search.first_use | small | query_to_results_pixels | ms | 1.168, -6.854, 0.7126, -2.191 | -0.7391 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -2.687, -5.974, 1.636, 5.834 | -0.5255 |
| native | search.query | busy | gtk_results_drawn | ms | 3.991, 17.85, -1.323, 31.43 | 10.92 |
| native | search.query | small | gtk_results_drawn | ms | 9.907, 1.153, 1.662, 7.898 | 4.78 |
