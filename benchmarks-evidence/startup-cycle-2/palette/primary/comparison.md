# Paired benchmark experiment

Host **primary**, topic **startup**. Baseline `73e7781c30ae734d9c1cd74ad2d4ceca16748ec2` and candidate `3b81e2e22702bfb93ddd1fe5e2b25fc78e92578f`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.shutdown | busy | process_exit | ms | -0.05632, 1.518, -0.008535, -0.02143 | -0.01499 |
| native | lifecycle.shutdown | small | process_exit | ms | 0.2314, -50.08, 0.01836, -0.01107 | 0.003643 |
| native | lifecycle.startup | busy | first_dock_pixels | ms | -341.5, -151.9, -362.1, -328.7 | -335.1 |
| native | lifecycle.startup | busy | functional_readiness | ms | -322.4, -123.7, -351.1, -336.1 | -329.3 |
| native | lifecycle.startup | small | first_dock_pixels | ms | -312.1, -475.5, -481.9, -345 | -410.3 |
| native | lifecycle.startup | small | functional_readiness | ms | -303, -463.9, -473.5, -325.9 | -394.9 |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -356.9, -285.6, -274.5, -412.4 | -321.3 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -285.1, -283, -269.8, -392.1 | -284.1 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | -320.2, -417.7, -671.4, -261.3 | -369 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | -349.5, -444.2, -672, -259.2 | -396.9 |
| native | search.first_use | busy | palette_focused | ms | 16.37, 23.07, 15.55, 21.19 | 18.78 |
| native | search.first_use | busy | query_to_results_pixels | ms | 17.54, 15.45, 16.76, -13.33 | 16.11 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | 43.88, 49.25, 30.24, 4.815 | 37.06 |
| native | search.first_use | small | palette_focused | ms | 15.15, 15.34, 19.37, 16.92 | 16.13 |
| native | search.first_use | small | query_to_results_pixels | ms | -10.91, 3.08, 3.481, -8.357 | -2.638 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | 5.201, 18, 23.26, 9.567 | 13.78 |
