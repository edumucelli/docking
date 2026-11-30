# Paired benchmark experiment

Host **primary**, topic **search**. Baseline `e8c2cd67f56371786091e69683c525c574332d26` and candidate `2ed5adc994b32bacdf7206265509459ac2ee833b`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -151.7, -187.3, -152.3, -181.7 | -167 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -156.1, -197.7, -162.1, -175.8 | -168.9 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | -114.9, -175.7, -119.5, -166.4 | -142.9 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | -154.4, -174.8, -114.8, -181.9 | -164.6 |
| native | search.first_use | busy | palette_focused | ms | 5.421, -6.316, -4.324, 5.717 | 0.5485 |
| native | search.first_use | busy | query_to_results_pixels | ms | -59.51, -67.95, -59.98, -56.32 | -59.74 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -54.75, -71.73, -64.83, -52.03 | -59.79 |
| native | search.first_use | small | palette_focused | ms | -6.612, 6.463, -0.5486, -4.896 | -2.722 |
| native | search.first_use | small | query_to_results_pixels | ms | -73.9, -67.54, -57.3, -40.92 | -62.42 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -71.24, -66.46, -61.26, -45.27 | -63.86 |
| native | search.query | busy | gtk_results_drawn | ms | -61.42, -80.55, -58.4, -59.18 | -60.3 |
| native | search.query | small | gtk_results_drawn | ms | -56.7, -55.87, -53.94, -58.92 | -56.28 |
