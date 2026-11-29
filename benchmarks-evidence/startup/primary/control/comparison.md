# Paired benchmark experiment

Host **primary**, topic **startup**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `013d1fc891a4bb91990a082c8df11b62caa80177`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.shutdown | busy | process_exit | ms | 51.24, -49.99, -3.154, 1.526 | -0.8144 |
| native | lifecycle.shutdown | small | process_exit | ms | 0.02625, -3.494, 0.3975, 6.14 | 0.2119 |
| native | lifecycle.startup | busy | first_dock_pixels | ms | 159.1, -270.9, -235.2, 41.91 | -96.63 |
| native | lifecycle.startup | busy | functional_readiness | ms | 157.6, -302.9, -264.4, 29.22 | -117.6 |
| native | lifecycle.startup | small | first_dock_pixels | ms | 661.2, 42.83, -68.47, -221.6 | -12.82 |
| native | lifecycle.startup | small | functional_readiness | ms | 652.8, 60.73, -65.33, -191.2 | -2.297 |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | 327.7, -250.7, -106, -86.27 | -96.13 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | 394.6, -285, -166.4, -32.98 | -99.68 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 1970, -398, -8.18, -131 | -69.61 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | —, -460.1, -29.78, -148.3 | — |
| native | search.first_use | busy | palette_focused | ms | -0.08836, 3.709, -1.372, -7.556 | -0.7301 |
| native | search.first_use | busy | query_to_results_pixels | ms | 7.268, 10.44, -14.96, -11.13 | -1.931 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | 19.71, -36.29, -17.24, -27.07 | -22.16 |
| native | search.first_use | small | palette_focused | ms | 58.74, 5.397, 6.899, 2.292 | 6.148 |
| native | search.first_use | small | query_to_results_pixels | ms | 107.5, 35.67, 19.23, -8.745 | 27.45 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | 170.1, 19.56, 21.49, 0.4906 | 20.52 |
