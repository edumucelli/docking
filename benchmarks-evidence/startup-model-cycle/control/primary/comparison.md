# Paired benchmark experiment

Host **primary**, topic **startup**. Baseline `e8c2cd67f56371786091e69683c525c574332d26` and candidate `e8c2cd67f56371786091e69683c525c574332d26`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.shutdown | busy | process_exit | ms | -0.09969, 0.02651, -0.04093, -0.05029 | -0.04561 |
| native | lifecycle.shutdown | small | process_exit | ms | 0.02613, -0.04845, 0.05463, 0.001804 | 0.01397 |
| native | lifecycle.startup | busy | first_dock_pixels | ms | 18.5, 67.58, -18.28, -14.51 | 1.997 |
| native | lifecycle.startup | busy | functional_readiness | ms | 12.66, 68.4, -16.19, -2.356 | 5.153 |
| native | lifecycle.startup | small | first_dock_pixels | ms | -21.59, 27.29, 25.61, 9.396 | 17.5 |
| native | lifecycle.startup | small | functional_readiness | ms | -13.13, 18.93, 26.11, 10.69 | 14.81 |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -45.11, -24.89, -15.11, 17.39 | -20 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -68.36, -10.51, -17.04, 28.45 | -13.78 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | -0.8028, 1.768, 96.5, -9.941 | 0.4828 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 14.82, 2.065, 104.2, 0.4387 | 8.442 |
| native | search.first_use | busy | palette_focused | ms | -0.04453, 0.4095, -0.07884, 0.3275 | 0.1415 |
| native | search.first_use | busy | query_to_results_pixels | ms | -8.363, 12.64, 0.5344, 2.644 | 1.589 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -8.217, 8.875, -6.395, 5.701 | -0.3469 |
| native | search.first_use | small | palette_focused | ms | 0.3421, -0.2039, 3.332, -0.123 | 0.1095 |
| native | search.first_use | small | query_to_results_pixels | ms | 1.461, -8.908, -6.999, -6.286 | -6.642 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | 4.169, -9.939, 3.057, -8.061 | -2.502 |
