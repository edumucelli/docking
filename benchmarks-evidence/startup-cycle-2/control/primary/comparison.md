# Paired benchmark experiment

Host **primary**, topic **startup**. Baseline `73e7781c30ae734d9c1cd74ad2d4ceca16748ec2` and candidate `73e7781c30ae734d9c1cd74ad2d4ceca16748ec2`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.shutdown | busy | process_exit | ms | -100.3, -0.2736, 50.49, 51.4 | 25.11 |
| native | lifecycle.shutdown | small | process_exit | ms | -102.1, -52.18, 0.2451, 105 | -25.97 |
| native | lifecycle.startup | busy | first_dock_pixels | ms | -1486, -529.1, 779.6, 924.9 | 125.2 |
| native | lifecycle.startup | busy | functional_readiness | ms | -1554, -536.7, 776.9, 935.9 | 120.1 |
| native | lifecycle.startup | small | first_dock_pixels | ms | -934.3, -1236, 14.17, 824.6 | -460.1 |
| native | lifecycle.startup | small | functional_readiness | ms | -944.7, -1241, 16.97, 820.9 | -463.9 |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -1722, -708.9, 835.8, 432.8 | -138 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -1779, -733.3, 880.4, 485 | -124.1 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | -709.7, -1153, 41.14, 1154 | -334.3 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | -917.3, -1323, 52.35, 1186 | -432.5 |
| native | search.first_use | busy | palette_focused | ms | -11.7, -10.21, -6.294, 3.01 | -8.25 |
| native | search.first_use | busy | query_to_results_pixels | ms | -101.6, -48.96, 53.96, 73.12 | 2.499 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -141.2, -61.49, 52.33, 48.25 | -6.621 |
| native | search.first_use | small | palette_focused | ms | -41.15, -2.992, 0.2335, 21.74 | -1.379 |
| native | search.first_use | small | query_to_results_pixels | ms | -81.81, -34.57, -7.117, -2.829 | -20.84 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -133.1, -39.25, -6.486, 64.05 | -22.87 |
