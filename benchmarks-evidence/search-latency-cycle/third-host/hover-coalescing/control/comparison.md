# Paired benchmark experiment

Host **third**, topic **hover**. Baseline `4b48b202547b7086dd6c3306a9ef386a0d37fdc2` and candidate `4b48b202547b7086dd6c3306a9ef386a0d37fdc2`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | 13.74, 3.253, 13.97, -10.56 | 8.495 |
| native | autohide.reveal | small | first_dock_pixels | ms | -15.42, 3.597, 25.34, -6.639 | -1.521 |
| native | hover.continuous | busy | capture_interval | ms | 0.3382, -0.1252, -0.2723, -0.1544 | -0.1398 |
| native | hover.continuous | busy | first_tracked_motion | ms | 5.079, -1.669, 1.012, -9.907 | -0.3284 |
| native | hover.continuous | busy | input_interval | ms | -0.004603, -0.003764, -2.9e-05, -0.001059 | -0.002411 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | 1.385, -4.218, -1.147, 7.614 | 0.119 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | 2.041, -4.644, -0.441, -5.305 | -2.543 |
| native | hover.continuous | small | capture_interval | ms | 0.2409, 0.7362, -0.6494, -0.1185 | 0.06121 |
| native | hover.continuous | small | first_tracked_motion | ms | 6.068, 1.972, 1.527, -1.566 | 1.749 |
| native | hover.continuous | small | input_interval | ms | 0.001008, -0.004647, -0.001443, -0.003932 | -0.002687 |
| native | hover.continuous | small | longest_gap_while_moving | ms | -4.296, 2.639, -2.123, -11.36 | -3.21 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | -1.157, -3.273, -10.51, -6.921 | -5.097 |
| native | hover.sweep | busy | capture_interval | ms | -0.5264, -0.02089, -0.1532, 0.1507 | -0.08705 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 0, 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | -5.523, 2.476, -2.448, 4.395 | 0.014 |
| native | hover.sweep | busy | visible_changes | count | 1, -3, -1, -1 | -1 |
| native | hover.sweep | busy | visible_gap | ms | -0.5992, 0.1539, -0.1036, 0.5044 | 0.02514 |
| native | hover.sweep | small | capture_interval | ms | -0.2631, -0.2772, -0.7817, -0.8652 | -0.5294 |
| native | hover.sweep | small | gaps_over_budget | count | 1, -2, 1, 0 | 0.5 |
| native | hover.sweep | small | longest_visible_gap | ms | 11.01, -5.358, 4.528, 0.6395 | 2.584 |
| native | hover.sweep | small | visible_changes | count | 0, 2, -1, -1 | -0.5 |
| native | hover.sweep | small | visible_gap | ms | -0.3723, 0.147, -0.2878, -0.3406 | -0.3142 |
| native | hover.zoom | busy | first_change | ms | 0.6896, -6.671, -1.797, 5.675 | -0.5539 |
| native | hover.zoom | small | first_change | ms | -0.6344, 2.637, -6.155, -2.676 | -1.655 |
