# Paired benchmark experiment

Host **third**, topic **search**. Baseline `e8c2cd67f56371786091e69683c525c574332d26` and candidate `e8c2cd67f56371786091e69683c525c574332d26`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -0.7871, -4.688, -23.62, 20.61 | -2.738 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | 3.702, 13, -25.79, 20.45 | 8.349 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | -49.14, 1.248, 18.11, 6.929 | 4.089 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | -52.06, 0.9351, 17.12, 15.02 | 7.98 |
| native | search.first_use | busy | palette_focused | ms | -0.6143, -0.629, 5.339, -5.38 | -0.6217 |
| native | search.first_use | busy | query_to_results_pixels | ms | 18.61, 5.497, 0.06849, 12.31 | 8.904 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | 10.62, 10.2, -0.2325, 13.11 | 10.41 |
| native | search.first_use | small | palette_focused | ms | -2.666, -0.301, -10.5, -1.476 | -2.071 |
| native | search.first_use | small | query_to_results_pixels | ms | -4.189, 3.588, -8.421, -5.568 | -4.879 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -13.37, -6.496, -26.48, -7.135 | -10.25 |
| native | search.query | busy | gtk_results_drawn | ms | 0.8431, 23.96, 0.2716, 11.3 | 6.07 |
| native | search.query | small | gtk_results_drawn | ms | -11.21, -0.2626, -7.388, 14.95 | -3.825 |
