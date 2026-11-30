# Paired benchmark experiment

Host **third**, topic **startup**. Baseline `e8c2cd67f56371786091e69683c525c574332d26` and candidate `e8c2cd67f56371786091e69683c525c574332d26`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.shutdown | busy | process_exit | ms | 0.04454, -0.0473, 0.01281, -0.1328 | -0.01724 |
| native | lifecycle.shutdown | small | process_exit | ms | -0.03788, -0.03401, 0.05001, 0.02007 | -0.006973 |
| native | lifecycle.startup | busy | first_dock_pixels | ms | -7.542, 20.65, 22.07, -77.93 | 6.552 |
| native | lifecycle.startup | busy | functional_readiness | ms | -8.603, 24.43, 22.46, -81.57 | 6.928 |
| native | lifecycle.startup | small | first_dock_pixels | ms | 12.44, -13.9, -0.8823, -5.27 | -3.076 |
| native | lifecycle.startup | small | functional_readiness | ms | 12.43, -13.91, -0.8516, 2.867 | 1.007 |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -13.39, 3.285, -2.452, -29.83 | -7.921 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -13.67, -0.3808, 1.25, -20.93 | -7.027 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | -0.2037, -2.394, 10.65, -47.03 | -1.299 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 1.419, -2.675, 9.665, -44.11 | -0.6279 |
| native | search.first_use | busy | palette_focused | ms | 0.1516, -0.03126, 2.864, 0.2801 | 0.2158 |
| native | search.first_use | busy | query_to_results_pixels | ms | -2.688, 23.7, -2.998, 14.05 | 5.68 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -1.24, 27.47, -0.2197, 14.84 | 7.308 |
| native | search.first_use | small | palette_focused | ms | 0.438, -0.9524, 0.6771, -5.243 | -0.2572 |
| native | search.first_use | small | query_to_results_pixels | ms | 10.14, -13.88, -9.766, -8.359 | -9.063 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | 3.775, -6.422, -6.548, -6.717 | -6.485 |
