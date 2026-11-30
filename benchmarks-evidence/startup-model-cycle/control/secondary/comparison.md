# Paired benchmark experiment

Host **secondary**, topic **startup**. Baseline `e8c2cd67f56371786091e69683c525c574332d26` and candidate `e8c2cd67f56371786091e69683c525c574332d26`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.shutdown | busy | process_exit | ms | 0.06145, -0.0143, 0.01905, -0.04177 | 0.002373 |
| native | lifecycle.shutdown | small | process_exit | ms | -0.278, 0.1956, 0.1304, -0.2136 | -0.04157 |
| native | lifecycle.startup | busy | first_dock_pixels | ms | 6.591, 0.6708, -12.72, -52.42 | -6.027 |
| native | lifecycle.startup | busy | functional_readiness | ms | 10.32, 13.36, -29.69, -47.54 | -9.683 |
| native | lifecycle.startup | small | first_dock_pixels | ms | -64.54, -17.92, -0.3797, 23 | -9.149 |
| native | lifecycle.startup | small | functional_readiness | ms | -74.62, -17.52, 1.939, 24.66 | -7.791 |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -37.81, 78.18, 2.026, -44.37 | -17.89 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -22.37, 90.14, -25.69, -43.95 | -24.03 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | -14.09, 92.4, -31.89, -25.67 | -19.88 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | -35.14, 8.68, -41.61, -24.38 | -29.76 |
| native | search.first_use | busy | palette_focused | ms | 0.6775, 5.897, 6.214, 0.3851 | 3.287 |
| native | search.first_use | busy | query_to_results_pixels | ms | -23.3, 2.217, 24.05, -9.11 | -3.446 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -22.41, -1.843, 25.05, -5.576 | -3.71 |
| native | search.first_use | small | palette_focused | ms | 0.4659, -5.54, 0.07931, -0.5497 | -0.2352 |
| native | search.first_use | small | query_to_results_pixels | ms | -2.25, 2.163, -7.373, -8.791 | -4.812 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -3.718, -5.064, -0.8346, -7.735 | -4.391 |
