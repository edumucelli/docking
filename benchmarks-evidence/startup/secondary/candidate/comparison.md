# Paired benchmark experiment

Host **secondary**, topic **startup**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `f88fea01328a47d3b5a7113ad70c9ce3e04befbe`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.shutdown | busy | process_exit | ms | -0.02875, -0.0479, -0.03797, 0.01032 | -0.03336 |
| native | lifecycle.shutdown | small | process_exit | ms | 0.01014, 0.002322, -0.0733, -0.08696 | -0.03549 |
| native | lifecycle.startup | busy | first_dock_pixels | ms | 47.87, 20.89, 15.87, 75.41 | 34.38 |
| native | lifecycle.startup | busy | functional_readiness | ms | 54.5, 28.88, 48.66, 85.9 | 51.58 |
| native | lifecycle.startup | small | first_dock_pixels | ms | -208.2, -32.99, 12.14, 101.4 | -10.42 |
| native | lifecycle.startup | small | functional_readiness | ms | -210, -16.12, 27.97, 78.54 | 5.925 |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | 205.6, 160.5, 132.8, 162.9 | 161.7 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | 195.9, 155.1, 122.5, 180.7 | 167.9 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | -78.1, 126.6, 168.7, 162.4 | 144.5 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | -159.2, 110.7, 169.4, 166.6 | 138.6 |
| native | search.first_use | busy | palette_focused | ms | -3.074, -67.13, 5.823, -1.656 | -2.365 |
| native | search.first_use | busy | query_to_results_pixels | ms | 5.736, 7.958, 9.89, 5.294 | 6.847 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -1.415, -79.15, 7.684, 8.401 | 3.135 |
| native | search.first_use | small | palette_focused | ms | -2.688, 2.606, -1.573, -1.618 | -1.596 |
| native | search.first_use | small | query_to_results_pixels | ms | -10.06, -6.08, 23.3, 2.339 | -1.871 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -8.625, -5.52, 6.625, 9.793 | 0.5525 |
