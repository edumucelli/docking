# Paired benchmark experiment

Host **secondary**, topic **search**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `013d1fc891a4bb91990a082c8df11b62caa80177`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | search.match.256 |  | mean | ms | 0.1755, 2.443 | 1.309 |
| component | search.match.32 |  | mean | ms | -0.02938, 0.2679 | 0.1193 |
| component | search.merge.256 |  | mean | ms | -0.05406, 0.3637 | 0.1548 |
| component | search.merge.32 |  | mean | ms | 0.0121, 0.08901 | 0.05055 |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | 330.2, -159.4 | 85.42 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | 429.4, -151.3 | 139 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | -34.51, -13.65 | -24.08 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | -53.18, 4.066 | -24.56 |
| native | search.first_use | busy | palette_focused | ms | -5.327, -11.23 | -8.277 |
| native | search.first_use | busy | query_to_results_pixels | ms | 0.07121, -40.87 | -20.4 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | 6.885, -51.25 | -22.18 |
| native | search.first_use | small | palette_focused | ms | 1.262, 3.019 | 2.14 |
| native | search.first_use | small | query_to_results_pixels | ms | -11.14, -12.08 | -11.61 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -57.44, -10.52 | -33.98 |
| native | search.query | busy | gtk_results_drawn | ms | -37.35, 2.9 | -17.22 |
| native | search.query | small | gtk_results_drawn | ms | -6.274, 1.09 | -2.592 |
