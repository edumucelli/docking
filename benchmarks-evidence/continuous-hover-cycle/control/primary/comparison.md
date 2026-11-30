# Paired benchmark experiment

Host **primary**, topic **hover**. Baseline `4b48b202547b7086dd6c3306a9ef386a0d37fdc2` and candidate `4b48b202547b7086dd6c3306a9ef386a0d37fdc2`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | 2.628, -10.72, -4.76, 8.296 | -1.066 |
| native | autohide.reveal | small | first_dock_pixels | ms | -6.418, -4.182, 1.277, 0.7411 | -1.721 |
| native | hover.continuous | busy | capture_interval | ms | 0.2714, -0.3202, -0.1151, 0.07416 | -0.02047 |
| native | hover.continuous | busy | first_tracked_motion | ms | -4.656, 1.093, 4.89, 1.264 | 1.179 |
| native | hover.continuous | busy | input_interval | ms | 0.00246, 0.002499, 0.0001, -0.001481 | 0.00128 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | 2.214, 2.353, -10.48, 1.141 | 1.678 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | 1.483, 5.02, -1.876, 8.354 | 3.251 |
| native | hover.continuous | small | capture_interval | ms | 0.1417, -0.1557, -0.1126, 0.1145 | 0.000947 |
| native | hover.continuous | small | first_tracked_motion | ms | -5.575, 2.314, -3.21, 0.6599 | -1.275 |
| native | hover.continuous | small | input_interval | ms | 0.003681, -0.001876, 4.6e-05, 0.003437 | 0.001741 |
| native | hover.continuous | small | longest_gap_while_moving | ms | 4.865, -9.124, -3.191, -1.92 | -2.556 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | 15.82, 24.68, -7.223, 11.2 | 13.51 |
| native | hover.sweep | busy | capture_interval | ms | 0.3037, -1.074, 0.2039, 0.7364 | 0.2538 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 0, 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | 0.01955, 4.614, -7.044, 3.689 | 1.854 |
| native | hover.sweep | busy | visible_changes | count | -1, 0, 3, -1 | -0.5 |
| native | hover.sweep | busy | visible_gap | ms | 0.3016, -1.087, 0.2188, 0.8327 | 0.2602 |
| native | hover.sweep | small | capture_interval | ms | -0.2367, -0.2476, -0.4385, 0.3427 | -0.2422 |
| native | hover.sweep | small | gaps_over_budget | count | 0, 0, 0, 0 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | 0.3727, -1.448, -1.301, 2.559 | -0.4641 |
| native | hover.sweep | small | visible_changes | count | 2, 1, 1, 1 | 1 |
| native | hover.sweep | small | visible_gap | ms | -1.535, 1.178, -0.4848, 0.8966 | 0.2059 |
| native | hover.zoom | busy | first_change | ms | 0.7048, -15.4, -1.191, 0.0313 | -0.5796 |
| native | hover.zoom | small | first_change | ms | 0.8011, -0.181, 2.1, -0.01943 | 0.3908 |
