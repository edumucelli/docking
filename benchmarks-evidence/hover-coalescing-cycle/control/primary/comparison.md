# Paired benchmark experiment

Host **primary**, topic **hover**. Baseline `4b48b202547b7086dd6c3306a9ef386a0d37fdc2` and candidate `4b48b202547b7086dd6c3306a9ef386a0d37fdc2`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | -8.166, -0.61, -3.268, -1.472 | -2.37 |
| native | autohide.reveal | small | first_dock_pixels | ms | 14.68, 5.415, -0.7807, -3.63 | 2.317 |
| native | hover.continuous | busy | capture_interval | ms | 0.7037, 0.06714, 0.1006, -0.01066 | 0.08389 |
| native | hover.continuous | busy | first_tracked_motion | ms | 5.077, 3.644, -0.3135, 0.8076 | 2.226 |
| native | hover.continuous | busy | input_interval | ms | -0.000331, 0.000848, -0.000525, 0.000155 | -8.8e-05 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | 17.23, -2.759, 7.212, -7.187 | 2.226 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | -4.32, -6.401, 1.006, 34.65 | -1.657 |
| native | hover.continuous | small | capture_interval | ms | 0.03083, 0.00429, 0.252, -0.2509 | 0.01756 |
| native | hover.continuous | small | first_tracked_motion | ms | -0.9262, 1.633, -3.272, -5.746 | -2.099 |
| native | hover.continuous | small | input_interval | ms | 8e-06, 0.000253, 0.004593, -5.4e-05 | 0.0001305 |
| native | hover.continuous | small | longest_gap_while_moving | ms | -0.433, -1.468, 2.374, -0.5685 | -0.5007 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | 1.554, 5.779, 6.559, 16.89 | 6.169 |
| native | hover.sweep | busy | capture_interval | ms | 0.9902, -0.6208, 0.7737, -0.0139 | 0.3799 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 0, 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | 2.895, 1.841, 6.727, -4.317 | 2.368 |
| native | hover.sweep | busy | visible_changes | count | -4, 0, 0, 2 | 0 |
| native | hover.sweep | busy | visible_gap | ms | 0.9045, -0.6523, 0.7492, -0.09922 | 0.325 |
| native | hover.sweep | small | capture_interval | ms | -0.1729, 0.1012, -0.03105, -0.5715 | -0.102 |
| native | hover.sweep | small | gaps_over_budget | count | 0, 0, 0, 0 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | -0.9335, -1.327, 0.4016, -1.255 | -1.094 |
| native | hover.sweep | small | visible_changes | count | 0, 0, -1, 2 | 0 |
| native | hover.sweep | small | visible_gap | ms | -0.01752, 0.08433, -0.1589, -1.5 | -0.0882 |
| native | hover.zoom | busy | first_change | ms | 3.813, -1.224, 0.2296, -2.921 | -0.4973 |
| native | hover.zoom | small | first_change | ms | -12.25, 2.011, 0.7983, -0.4752 | 0.1616 |
