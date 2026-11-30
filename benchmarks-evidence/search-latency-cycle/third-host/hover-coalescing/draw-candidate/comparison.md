# Paired benchmark experiment

Host **third**, topic **hover**. Baseline `2e27cbc17f74657c6e15a7de925dd227a499f50f` and candidate `2f472318839111f3b1ac00f58b8154814f0f017d`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | 12.04, 11.13, -19.73, -1.649 | 4.739 |
| native | autohide.reveal | small | first_dock_pixels | ms | 5.737, 5.064, -1.48, -18.65 | 1.792 |
| native | hover.continuous | busy | capture_interval | ms | 0.8077, -0.8064, -0.08412, -0.2333 | -0.1587 |
| native | hover.continuous | busy | first_tracked_motion | ms | -20.34, -22.25, -6.256, -9.192 | -14.76 |
| native | hover.continuous | busy | input_interval | ms | -0.004696, 0.004032, 0.007479, -0.00136 | 0.001336 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | 8.077, 18.21, -2.038, 1.575 | 4.826 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | 23.69, -5.004, 1.247, -11.72 | -1.878 |
| native | hover.continuous | small | capture_interval | ms | -0.9168, 0.2996, -0.3414, 0.7194 | -0.02091 |
| native | hover.continuous | small | first_tracked_motion | ms | -32.33, -28.04, -19.46, -7.527 | -23.75 |
| native | hover.continuous | small | input_interval | ms | -0.002576, -0.003919, 0.006766, 0.007413 | 0.002095 |
| native | hover.continuous | small | longest_gap_while_moving | ms | 0.106, 9.622, -7.696, 22.4 | 4.864 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | -17.42, 1.073, 17.59, -2.604 | -0.7652 |
| native | hover.sweep | busy | capture_interval | ms | -0.601, -0.3339, -0.8834, -0.6669 | -0.6339 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 0, 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | 3.294, -5.526, 2.186, -6.231 | -1.67 |
| native | hover.sweep | busy | visible_changes | count | 0, -1, 0, 3 | 0 |
| native | hover.sweep | busy | visible_gap | ms | -0.3015, -0.04077, -0.4692, -1.093 | -0.3854 |
| native | hover.sweep | small | capture_interval | ms | 3.429, 2.203, 0.3276, -0.003488 | 1.265 |
| native | hover.sweep | small | gaps_over_budget | count | 1, -1, -1, 1 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | 2.402, -12.8, -10.41, 11.88 | -4.002 |
| native | hover.sweep | small | visible_changes | count | 0, 0, 1, 1 | 0.5 |
| native | hover.sweep | small | visible_gap | ms | 0.688, 0.7558, 0.1609, -0.1694 | 0.4244 |
| native | hover.zoom | busy | first_change | ms | -25.54, -21.93, -14.86, -17.87 | -19.9 |
| native | hover.zoom | small | first_change | ms | -18.28, -13.93, -29.29, -13.14 | -16.1 |
