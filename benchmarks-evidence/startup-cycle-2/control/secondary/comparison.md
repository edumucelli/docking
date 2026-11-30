# Paired benchmark experiment

Host **secondary**, topic **startup**. Baseline `73e7781c30ae734d9c1cd74ad2d4ceca16748ec2` and candidate `73e7781c30ae734d9c1cd74ad2d4ceca16748ec2`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.shutdown | busy | process_exit | ms | 51.07, -16.84, -51.79, -0.7776 | -8.811 |
| native | lifecycle.shutdown | small | process_exit | ms | -53.28, -52.78, -50.91, 1.17 | -51.85 |
| native | lifecycle.startup | busy | first_dock_pixels | ms | 162.5, 65.08, 71.38, -202.6 | 68.23 |
| native | lifecycle.startup | busy | functional_readiness | ms | 169.8, 109.4, 60.42, -200.3 | 84.92 |
| native | lifecycle.startup | small | first_dock_pixels | ms | -124.7, -339, -241.3, 513.9 | -183 |
| native | lifecycle.startup | small | functional_readiness | ms | -121.2, -338.2, -259.9, 513.3 | -190.6 |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -138.8, 38.63, -84.93, -121.2 | -103.1 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -117.9, 240, -71.52, -111.3 | -91.4 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | -120.3, -243.7, -121.6, 455.8 | -120.9 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | -95.17, -242.7, -182.1, 490.8 | -138.6 |
| native | search.first_use | busy | palette_focused | ms | -22.64, 1.745, 16.05, 0.9117 | 1.328 |
| native | search.first_use | busy | query_to_results_pixels | ms | 19.3, 0.7444, 26.97, 7.92 | 13.61 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -13.76, 12.99, 24.48, 34.49 | 18.73 |
| native | search.first_use | small | palette_focused | ms | -8.31, -11.45, -12.2, 19.72 | -9.879 |
| native | search.first_use | small | query_to_results_pixels | ms | -12.84, 8.979, -29.36, 6.42 | -3.21 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -34.47, -2.427, -36.2, 33.09 | -18.45 |
