# Paired benchmark experiment

Host **primary**, topic **search**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `28fe374f9f2ca8452579a88de17269955d978efa`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | search.match.256 |  | mean | ms | -0.2468, -0.3475, 0.1421 | -0.2468 |
| component | search.match.32 |  | mean | ms | -0.2151, -0.01899, 0.01556 | -0.01899 |
| component | search.merge.256 |  | mean | ms | -0.1987, -0.005606, -1.629 | -0.1987 |
| component | search.merge.32 |  | mean | ms | 0.04473, -0.002496, 0.02864 | 0.02864 |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | 33.84, 214.8, 141.6 | 141.6 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | 33.21, 228.3, 120.3 | 120.3 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 67.08, 246.8, 69.68 | 69.68 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 92.23, 241.9, 14.72 | 92.23 |
| native | search.first_use | busy | palette_focused | ms | -0.03669, -5.376, 6.068 | -0.03669 |
| native | search.first_use | busy | query_to_results_pixels | ms | -15.16, -9.565, 23.16 | -9.565 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -15.9, -16.99, 28.72 | -15.9 |
| native | search.first_use | small | palette_focused | ms | 0.09653, 0.1769, -7.704 | 0.09653 |
| native | search.first_use | small | query_to_results_pixels | ms | -13.36, 4.493, -4.653 | -4.653 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -11.35, 11.47, -19.83 | -11.35 |
| native | search.query | busy | gtk_results_drawn | ms | -7.158, -3.185, -6.383 | -6.383 |
| native | search.query | small | gtk_results_drawn | ms | 3.018, -3.263, 0.1649 | 0.1649 |
