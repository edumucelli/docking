# Paired benchmark experiment

Host **secondary**, topic **search**. Baseline `e8c2cd67f56371786091e69683c525c574332d26` and candidate `2ed5adc994b32bacdf7206265509459ac2ee833b`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -26.3, 53.94, -4.01, 44.8 | 20.4 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -23.36, 34.46, -42.03, 39.73 | 5.547 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 11.44, -35.73, -2.128, -12.01 | -7.066 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 8.716, -33.57, -6.544, 16.12 | 1.086 |
| native | search.first_use | busy | palette_focused | ms | -0.6395, 0.8745, -13.91, 7.848 | 0.1175 |
| native | search.first_use | busy | query_to_results_pixels | ms | -48.63, -42.33, -47.47, -41.03 | -44.9 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -45.78, -48.56, -56.11, -35.73 | -47.17 |
| native | search.first_use | small | palette_focused | ms | 0.9649, 2.775, 0.5239, -2.433 | 0.7444 |
| native | search.first_use | small | query_to_results_pixels | ms | -71.03, -51.37, -61.64, -54.79 | -58.22 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -69.83, -56.82, -62.86, -52.45 | -59.84 |
| native | search.query | busy | gtk_results_drawn | ms | -90.07, -60.78, -69.62, -69.36 | -69.49 |
| native | search.query | small | gtk_results_drawn | ms | -60.31, -61.92, -60.83, -56.95 | -60.57 |
