# Paired benchmark experiment

Host **secondary**, topic **hover**. Baseline `4b48b202547b7086dd6c3306a9ef386a0d37fdc2` and candidate `fa5bcda4dc2694012c5042b33357eac3980b668a`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | -6.485, 9.847, 15.24, 7.36 | 8.604 |
| native | autohide.reveal | small | first_dock_pixels | ms | 7.457, 4.306, -2.706, 13.55 | 5.881 |
| native | hover.continuous | busy | capture_interval | ms | -0.03831, -0.1512, 0.2472, -0.1766 | -0.09476 |
| native | hover.continuous | busy | first_tracked_motion | ms | -9.385, -69.29, -9.808, -19.37 | -14.59 |
| native | hover.continuous | busy | input_interval | ms | 0.000552, 0.002403, 0.000208, -0.001677 | 0.00038 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | 9.28, -18.69, 7.382, -5.357 | 1.012 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | 2.491, 26.31, 26.48, -4.838 | 14.4 |
| native | hover.continuous | small | capture_interval | ms | 0.1679, 0.05766, 0.2136, 0.06882 | 0.1183 |
| native | hover.continuous | small | first_tracked_motion | ms | 4.551, -11.19, -9.204, -7.035 | -8.119 |
| native | hover.continuous | small | input_interval | ms | 0.000152, -0.000145, 0.000848, -0.001012 | 3.5e-06 |
| native | hover.continuous | small | longest_gap_while_moving | ms | -2.915, -14.55, 4.565, -8.14 | -5.527 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | 15.17, -22.22, -2.084, 7.247 | 2.582 |
| native | hover.sweep | busy | capture_interval | ms | 0.01079, 0.06704, -0.1108, 0.1089 | 0.03891 |
| native | hover.sweep | busy | gaps_over_budget | count | 1, 0, 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | 35.08, 0.9091, 1.085, -2.33 | 0.9972 |
| native | hover.sweep | busy | visible_changes | count | 0, 0, 3, 2 | 1 |
| native | hover.sweep | busy | visible_gap | ms | -0.09662, -0.371, -0.1837, 0.383 | -0.1401 |
| native | hover.sweep | small | capture_interval | ms | -0.02294, 0.4363, 0.1305, 0.01673 | 0.07359 |
| native | hover.sweep | small | gaps_over_budget | count | 0, 1, 2, 0 | 0.5 |
| native | hover.sweep | small | longest_visible_gap | ms | -1.835, 8.134, 17.45, -3.905 | 3.15 |
| native | hover.sweep | small | visible_changes | count | 2, 0, -2, -1 | -0.5 |
| native | hover.sweep | small | visible_gap | ms | 1.611, 1.968, 1.418, 0.5691 | 1.514 |
| native | hover.zoom | busy | first_change | ms | 13.16, -5.092, -6.077, -20.78 | -5.584 |
| native | hover.zoom | small | first_change | ms | -20.58, -13.33, -12.46, -24.65 | -16.95 |
