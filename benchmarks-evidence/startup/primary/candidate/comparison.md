# Paired benchmark experiment

Host **primary**, topic **startup**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `f88fea01328a47d3b5a7113ad70c9ce3e04befbe`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | lifecycle.shutdown | busy | process_exit | ms | 3.203, 1.414, 51.64, 1.292 | 2.308 |
| native | lifecycle.shutdown | small | process_exit | ms | -0.7018, -2.065, 49.5, -51.51 | -1.383 |
| native | lifecycle.startup | busy | first_dock_pixels | ms | -564.7, -516.8, -865.9, -1026 | -715.3 |
| native | lifecycle.startup | busy | functional_readiness | ms | -515.6, -473.1, -780.3, -934.3 | -648 |
| native | lifecycle.startup | small | first_dock_pixels | ms | -529.6, -640.4, -299.6, -436.8 | -483.2 |
| native | lifecycle.startup | small | functional_readiness | ms | -509.5, -606.2, -329.2, -456.4 | -483 |
| native | lifecycle.startup_search_enabled | busy | first_dock_pixels | ms | -484.2, -491, -341.3, -472.1 | -478.2 |
| native | lifecycle.startup_search_enabled | busy | functional_readiness | ms | -553.1, -482, -509.6, -475.7 | -495.8 |
| native | lifecycle.startup_search_enabled | small | first_dock_pixels | ms | -646.6, -771, -558.7, -578.7 | -612.7 |
| native | lifecycle.startup_search_enabled | small | functional_readiness | ms | -695.4, -762.8, -639, -635.9 | -667.2 |
| native | search.first_use | busy | palette_focused | ms | 4.083, 2.009, 0.5472, -4.362 | 1.278 |
| native | search.first_use | busy | query_to_results_pixels | ms | -17.47, 25, 17.81, -20.37 | 0.1707 |
| native | search.first_use | busy | shortcut_to_results_pixels | ms | -12.48, 15.24, 17.38, -25.11 | 1.379 |
| native | search.first_use | small | palette_focused | ms | -20.69, -0.3971, -6.327, -1.448 | -3.887 |
| native | search.first_use | small | query_to_results_pixels | ms | 4.694, -16.63, -11.55, 5.414 | -3.43 |
| native | search.first_use | small | shortcut_to_results_pixels | ms | -28.64, -26.69, -28.55, -1.54 | -27.62 |
