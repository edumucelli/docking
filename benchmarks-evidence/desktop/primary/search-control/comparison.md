# Paired benchmark experiment

Host **primary**, topic **search**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `013d1fc891a4bb91990a082c8df11b62caa80177`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | search.match.256 |  | mean | ms | 1.051, -0.02259 | 0.5142 |
| component | search.match.32 |  | mean | ms | 0.04488, -0.07884 | -0.01698 |
| component | search.merge.256 |  | mean | ms | 0.07515, -0.1157 | -0.02028 |
| component | search.merge.32 |  | mean | ms | 0.006953, -0.04386 | -0.01846 |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -12.92, -1.939 | -7.428 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | 7.922, -51.4 | -21.74 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 23.03, -135.3 | -56.13 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 14.14, -175.4 | -80.65 |
| native | search.first_use | busy | palette_focused | ms | 4.827, -1.497 | 1.665 |
| native | search.first_use | busy | query_to_results_pixels | ms | 8.967, 6.644 | 7.806 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | 16.53, 12.24 | 14.38 |
| native | search.first_use | small | palette_focused | ms | -0.9005, -0.631 | -0.7658 |
| native | search.first_use | small | query_to_results_pixels | ms | -8.094, 6.212 | -0.941 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -14.09, 2.584 | -5.754 |
| native | search.query | busy | gtk_results_drawn | ms | -3.806, 9.795 | 2.994 |
| native | search.query | small | gtk_results_drawn | ms | 5.093, -1.318 | 1.887 |
