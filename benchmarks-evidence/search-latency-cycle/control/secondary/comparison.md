# Paired benchmark experiment

Host **secondary**, topic **search**. Baseline `e8c2cd67f56371786091e69683c525c574332d26` and candidate `e8c2cd67f56371786091e69683c525c574332d26`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | 6.235, 7.192, -35.37, -166.9 | -14.57 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -10.72, 14.34, -19.2, -214.3 | -14.96 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | -11.61, -8.579, 44.23, -247.2 | -10.09 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | -18.19, -15.49, 50.01, -272.8 | -16.84 |
| native | search.first_use | busy | palette_focused | ms | 1.557, -2.392, 0.3964, 3.928 | 0.9767 |
| native | search.first_use | busy | query_to_results_pixels | ms | -7.872, -5.186, 9.228, 0.3586 | -2.414 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -11.74, -6.543, 11.7, -20.69 | -9.142 |
| native | search.first_use | small | palette_focused | ms | -1.642, 2.571, 5.243, -0.7429 | 0.9141 |
| native | search.first_use | small | query_to_results_pixels | ms | -15.71, -10.19, 19.59, -22.13 | -12.95 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -19.26, -7.041, 26.28, -17.49 | -12.27 |
| native | search.query | busy | gtk_results_drawn | ms | 28.08, -16.8, -23.17, 0.03893 | -8.38 |
| native | search.query | small | gtk_results_drawn | ms | 1.528, -47.57, 10.02, 0.3441 | 0.936 |
