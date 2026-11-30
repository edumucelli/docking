# Paired benchmark experiment

Host **primary**, topic **search**. Baseline `c6085f6580af31924707ced9b350492a1726a24f` and candidate `c045e7fd91666e407454858de58329c46a7613c3`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -16.1, -15.93 | -16.02 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -19.05, 4.458 | -7.296 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 54.67, -52.28 | 1.195 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 54.89, -55.3 | -0.2051 |
| native | search.first_use | busy | palette_focused | ms | 5.993, 0.002072 | 2.998 |
| native | search.first_use | busy | query_to_results_pixels | ms | -40.18, -64.69 | -52.43 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -36.91, -72.33 | -54.62 |
| native | search.first_use | small | palette_focused | ms | -1.301, 0.6293 | -0.336 |
| native | search.first_use | small | query_to_results_pixels | ms | -63.71, -58.39 | -61.05 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -67.81, -59.27 | -63.54 |
| native | search.query | busy | gtk_results_drawn | ms | -79.01, -57.89 | -68.45 |
| native | search.query | small | gtk_results_drawn | ms | -50.27, -61.24 | -55.75 |
