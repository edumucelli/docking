# Paired benchmark experiment

Host **third**, topic **search**. Baseline `c6085f6580af31924707ced9b350492a1726a24f` and candidate `c045e7fd91666e407454858de58329c46a7613c3`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -3.704, -11.4 | -7.554 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -3.031, -0.5416 | -1.787 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | 7.516, 1.837 | 4.676 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | 6.315, 7.783 | 7.049 |
| native | search.first_use | busy | palette_focused | ms | 5.293, 0.6356 | 2.964 |
| native | search.first_use | busy | query_to_results_pixels | ms | -62.13, -70.11 | -66.12 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -66.94, -61.03 | -63.99 |
| native | search.first_use | small | palette_focused | ms | -0.1821, -8.168 | -4.175 |
| native | search.first_use | small | query_to_results_pixels | ms | -64.32, -74.41 | -69.37 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -66.55, -78.55 | -72.55 |
| native | search.query | busy | gtk_results_drawn | ms | -62.09, -68.59 | -65.34 |
| native | search.query | small | gtk_results_drawn | ms | -54.83, -61.05 | -57.94 |
