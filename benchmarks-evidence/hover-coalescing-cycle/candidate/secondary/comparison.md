# Paired benchmark experiment

Host **secondary**, topic **hover**. Baseline `4b48b202547b7086dd6c3306a9ef386a0d37fdc2` and candidate `fa5bcda4dc2694012c5042b33357eac3980b668a`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | 17.5, -16.44, 12.39, -23.89 | -2.026 |
| native | autohide.reveal | small | first_dock_pixels | ms | -1.067, -2.914, -3.5, 6.59 | -1.99 |
| native | hover.continuous | busy | capture_interval | ms | -0.08326, -0.7661, 0.0353, -0.05551 | -0.06939 |
| native | hover.continuous | busy | first_tracked_motion | ms | -19.94, -25.83, -13.58, -19.26 | -19.6 |
| native | hover.continuous | busy | input_interval | ms | -0.000256, -0.002604, -0.001461, -0.000493 | -0.000977 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | 1.179, -6.067, 20.28, -32.44 | -2.444 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | -19.69, -32.01, -14.08, -19.74 | -19.71 |
| native | hover.continuous | small | capture_interval | ms | -0.01485, -0.1695, -0.2353, -0.2084 | -0.189 |
| native | hover.continuous | small | first_tracked_motion | ms | -11.86, -22.76, -23.11, -14.23 | -18.49 |
| native | hover.continuous | small | input_interval | ms | -0.00118, -0.001569, 0.000125, -0.000294 | -0.000737 |
| native | hover.continuous | small | longest_gap_while_moving | ms | 0.5546, -6.025, -3.252, -4.684 | -3.968 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | 8.34, 0.8105, 6.956, -3.336 | 3.883 |
| native | hover.sweep | busy | capture_interval | ms | 0.1094, -1.106, -0.9398, -0.3074 | -0.6236 |
| native | hover.sweep | busy | gaps_over_budget | count | 1, 0, -1, -1 | -0.5 |
| native | hover.sweep | busy | longest_visible_gap | ms | 20.68, -1.009, -7.878, -12.58 | -4.443 |
| native | hover.sweep | busy | visible_changes | count | -1, 4, 5, 4 | 4 |
| native | hover.sweep | busy | visible_gap | ms | 0.08084, -1.069, -1.464, -0.7402 | -0.9047 |
| native | hover.sweep | small | capture_interval | ms | -0.375, -0.445, -0.4932, -0.4755 | -0.4602 |
| native | hover.sweep | small | gaps_over_budget | count | -1, 1, 0, 0 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | -11.62, 12.57, 0.8222, -5.83 | -2.504 |
| native | hover.sweep | small | visible_changes | count | 3, -2, 0, 2 | 1 |
| native | hover.sweep | small | visible_gap | ms | -0.5844, 1.062, -1.091, -3.415 | -0.8379 |
| native | hover.zoom | busy | first_change | ms | 27.17, -11.95, -7.435, -10.34 | -8.888 |
| native | hover.zoom | small | first_change | ms | -20.4, -4.826, -12.51, -11.93 | -12.22 |
