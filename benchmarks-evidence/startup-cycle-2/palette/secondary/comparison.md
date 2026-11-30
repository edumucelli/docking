# Paired benchmark experiment

Host **secondary**, topic **startup**. Baseline `73e7781c30ae734d9c1cd74ad2d4ceca16748ec2` and candidate `3b81e2e22702bfb93ddd1fe5e2b25fc78e92578f`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.shutdown | busy | process_exit | ms | 0.07379, 50.56, 52.58, -0.8935 | 25.32 |
| native | lifecycle.shutdown | small | process_exit | ms | 0.05146, -2.098, 0.4422, -49.46 | -1.023 |
| native | lifecycle.startup | busy | first_dock_pixels | ms | 511.1, 179.6, 418.4, 155.2 | 299 |
| native | lifecycle.startup | busy | functional_readiness | ms | 579.7, 182.2, 436.3, 158.4 | 309.3 |
| native | lifecycle.startup | small | first_dock_pixels | ms | -417.5, -28.6, 526.9, -24.93 | -26.76 |
| native | lifecycle.startup | small | functional_readiness | ms | -399.3, -19.56, 566.5, -30.61 | -25.09 |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | 344.2, 381.4, 307.8, 294.7 | 326 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | 463.9, 416.5, 227.5, 298 | 357.2 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | -101.6, -210.8, 395.5, -213.6 | -156.2 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | -82.5, -96.46, 276.9, -181.2 | -89.48 |
| native | search.first_use | busy | palette_focused | ms | 56.87, 49.26, 40.89, 56.1 | 52.68 |
| native | search.first_use | busy | query_to_results_pixels | ms | 4.557, -23.18, 10.64, 24.33 | 7.6 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | 74.19, 50.35, 57.09, 75.82 | 65.64 |
| native | search.first_use | small | palette_focused | ms | 49.87, 15.26, 57.38, 28.14 | 39.01 |
| native | search.first_use | small | query_to_results_pixels | ms | 3.831, -15.56, -6.374, -22.89 | -10.97 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | 36.66, -5.547, 61.5, 15.74 | 26.2 |
