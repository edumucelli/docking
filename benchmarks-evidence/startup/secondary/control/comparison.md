# Paired benchmark experiment

Host **secondary**, topic **startup**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `013d1fc891a4bb91990a082c8df11b62caa80177`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.shutdown | busy | process_exit | ms | -0.4006, -0.07833, -0.01232, -50.21 | -0.2395 |
| native | lifecycle.shutdown | small | process_exit | ms | -0.003898, -0.01919, -0.04138, -49.48 | -0.03028 |
| native | lifecycle.startup | busy | first_dock_pixels | ms | -134, 28.63, -59.06, -8.341 | -33.7 |
| native | lifecycle.startup | busy | functional_readiness | ms | -142.1, 20.35, -26.43, -12.34 | -19.39 |
| native | lifecycle.startup | small | first_dock_pixels | ms | -305.1, 8.736, 37.76, -300.1 | -145.7 |
| native | lifecycle.startup | small | functional_readiness | ms | -300.2, 2.863, 31.01, -313.6 | -148.6 |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -544.1, -10.33, -109.7, -136.1 | -122.9 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -617.3, -12.52, -68.2, -166.6 | -117.4 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | -318.7, 36.88, 10.76, -371.4 | -154 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | -365.3, 39.95, 12.41, -365.7 | -176.5 |
| native | search.first_use | busy | palette_focused | ms | -19.6, -3.899, -6.108, 4.282 | -5.003 |
| native | search.first_use | busy | query_to_results_pixels | ms | -4.485, -4.215, 8.696, 12.69 | 2.241 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -29.44, 3.201, 5.381, 22.46 | 4.291 |
| native | search.first_use | small | palette_focused | ms | -10.1, -3.098, -4.678, -6.176 | -5.427 |
| native | search.first_use | small | query_to_results_pixels | ms | -30.2, 4.717, -9.308, -5.043 | -7.176 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -42.19, -1.665, -17.55, -1.312 | -9.606 |
