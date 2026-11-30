# Paired benchmark experiment

Host **primary**, topic **search**. Baseline `e8c2cd67f56371786091e69683c525c574332d26` and candidate `e8c2cd67f56371786091e69683c525c574332d26`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | 89.72, -71.76, 42.82, -29.91 | 6.453 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | 90.28, -78.11, 22.73, -26.36 | -1.817 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 21.81, 21.04, -26.77, 51.7 | 21.42 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 47.38, 37.1, -27.38, 64.79 | 42.24 |
| native | search.first_use | busy | palette_focused | ms | 4.816, 6.79, -8.552, 7.587 | 5.803 |
| native | search.first_use | busy | query_to_results_pixels | ms | -6.141, 9.379, 0.559, -7.608 | -2.791 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -0.5871, 20.54, -7.949, 3.374 | 1.394 |
| native | search.first_use | small | palette_focused | ms | 7.395, -0.189, -0.6031, 0.7273 | 0.2692 |
| native | search.first_use | small | query_to_results_pixels | ms | 20.6, 7.609, 7.996, -11.86 | 7.802 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | 21.56, -1.001, 5.72, -10.75 | 2.36 |
| native | search.query | busy | gtk_results_drawn | ms | -1.015, 5.187, -2.19, 28.36 | 2.086 |
| native | search.query | small | gtk_results_drawn | ms | 2.478, -3.718, 4.989, -1.457 | 0.5104 |
