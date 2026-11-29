# Paired benchmark experiment

Host **secondary**, topic **search**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `28fe374f9f2ca8452579a88de17269955d978efa`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | search.match.256 |  | mean | ms | -1.966, -0.4366, 1.019 | -0.4366 |
| component | search.match.32 |  | mean | ms | -0.3993, -0.1384, -0.07258 | -0.1384 |
| component | search.merge.256 |  | mean | ms | -0.4728, 0.09584, 0.6125 | 0.09584 |
| component | search.merge.32 |  | mean | ms | -0.0689, -0.0335, 0.00361 | -0.0335 |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | 130.6, 577.9, 171.2 | 171.2 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | 132.4, 502.3, 180.6 | 180.6 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 42.46, 898.4, 459.2 | 459.2 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 58.6, 985.5, 459.6 | 459.6 |
| native | search.first_use | busy | palette_focused | ms | 0.8813, 20.75, -8.833 | 0.8813 |
| native | search.first_use | busy | query_to_results_pixels | ms | 10.63, 19.55, -3.067 | 10.63 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | 18.91, 46.8, -14.65 | 18.91 |
| native | search.first_use | small | palette_focused | ms | -26.66, 15.46, -2.41 | -2.41 |
| native | search.first_use | small | query_to_results_pixels | ms | -3.855, 36.61, -2.019 | -2.019 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -46.19, 61.11, -6.256 | -6.256 |
| native | search.query | busy | gtk_results_drawn | ms | 15.23, 10.57, -17.01 | 10.57 |
| native | search.query | small | gtk_results_drawn | ms | 5.15, 16.74, -45.48 | 5.15 |
