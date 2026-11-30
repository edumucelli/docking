# Paired benchmark experiment

Host **third**, topic **search**. Baseline `e8c2cd67f56371786091e69683c525c574332d26` and candidate `2ed5adc994b32bacdf7206265509459ac2ee833b`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -6.698, -2.544, -27.44, 47.56 | -4.621 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | 5.723, -6.552, -32.11, 46.96 | -0.4148 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 29.75, 0.3397, -15.08, -4.105 | -1.882 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 30.59, -1.377, -23.89, -8.781 | -5.079 |
| native | search.first_use | busy | palette_focused | ms | 0.2243, -1.033, -5.899, -2.065 | -1.549 |
| native | search.first_use | busy | query_to_results_pixels | ms | -50.41, -72.15, -70.39, -68.68 | -69.54 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -50.72, -73.59, -67.16, -71.82 | -69.49 |
| native | search.first_use | small | palette_focused | ms | -7.709, -0.4092, 7.973, 7.997 | 3.782 |
| native | search.first_use | small | query_to_results_pixels | ms | -55.29, -48.95, -62.75, -47.02 | -52.12 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -63.8, -44.87, -59.63, -32.67 | -52.25 |
| native | search.query | busy | gtk_results_drawn | ms | -45.91, -71.13, -78.28, -59.59 | -65.36 |
| native | search.query | small | gtk_results_drawn | ms | -64.15, -72.2, -56.85, -64.93 | -64.54 |
