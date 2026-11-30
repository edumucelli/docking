# Paired benchmark experiment

Host **secondary**, topic **search**. Baseline `c6085f6580af31924707ced9b350492a1726a24f` and candidate `c045e7fd91666e407454858de58329c46a7613c3`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -119.9, 19.43 | -50.26 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -91.63, 19.2 | -36.22 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 77.63, -20.8 | 28.41 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 82.12, -17.77 | 32.17 |
| native | search.first_use | busy | palette_focused | ms | 5.158, 3.415 | 4.286 |
| native | search.first_use | busy | query_to_results_pixels | ms | -52.99, -37.49 | -45.24 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -50.51, -32.48 | -41.49 |
| native | search.first_use | small | palette_focused | ms | 5.566, 1.971 | 3.768 |
| native | search.first_use | small | query_to_results_pixels | ms | -48.83, -43.11 | -45.97 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -38.37, -45.92 | -42.15 |
| native | search.query | busy | gtk_results_drawn | ms | -67.75, -52.58 | -60.17 |
| native | search.query | small | gtk_results_drawn | ms | -55.57, -53.75 | -54.66 |
