# Paired benchmark experiment

Host **primary**, topic **hover**. Baseline `4b48b202547b7086dd6c3306a9ef386a0d37fdc2` and candidate `fa5bcda4dc2694012c5042b33357eac3980b668a`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | -12.34, 6.227, -1.447, 4.203 | 1.378 |
| native | autohide.reveal | small | first_dock_pixels | ms | 9.853, 7.757, -5.961, -5.511 | 1.123 |
| native | hover.continuous | busy | capture_interval | ms | 0.05906, -0.002735, 0.09478, -0.1668 | 0.02816 |
| native | hover.continuous | busy | first_tracked_motion | ms | -20.96, -17.4, -22.63, -20.52 | -20.74 |
| native | hover.continuous | busy | input_interval | ms | 0.000653, -0.002838, 0.00081, -6.4e-05 | 0.0002945 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | 1.917, 5.569, -7.795, -0.08368 | 0.9165 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | -4.143, 3.788, 1.603, -19.09 | -1.27 |
| native | hover.continuous | small | capture_interval | ms | 0.08226, -0.07954, 0.1379, -0.1172 | 0.001364 |
| native | hover.continuous | small | first_tracked_motion | ms | -15.43, -17.99, -18.13, -17.88 | -17.94 |
| native | hover.continuous | small | input_interval | ms | 0.00011, -0.000246, 0.000804, 0.000787 | 0.0004485 |
| native | hover.continuous | small | longest_gap_while_moving | ms | 0.6684, -10.93, 0.8769, -1.365 | -0.3481 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | -0.8368, -2.978, 1.061, -3.364 | -1.908 |
| native | hover.sweep | busy | capture_interval | ms | 0.4259, 0.2346, 0.2529, -0.1465 | 0.2438 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 0, 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | 1.09, 2.861, -3.864, 2.228 | 1.659 |
| native | hover.sweep | busy | visible_changes | count | 1, 0, 2, -2 | 0.5 |
| native | hover.sweep | busy | visible_gap | ms | 0.3406, 0.2816, 0.3442, 0.2785 | 0.3111 |
| native | hover.sweep | small | capture_interval | ms | -0.02428, 0.1437, 0.2096, -0.2104 | 0.05971 |
| native | hover.sweep | small | gaps_over_budget | count | 0, 0, 0, 0 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | -0.03699, -0.2638, -2.095, -0.126 | -0.1949 |
| native | hover.sweep | small | visible_changes | count | -1, 1, 0, 0 | 0 |
| native | hover.sweep | small | visible_gap | ms | 0.09141, 1.337, 0.2175, 0.1725 | 0.195 |
| native | hover.zoom | busy | first_change | ms | -11.1, -13, -11.38, -16.74 | -12.19 |
| native | hover.zoom | small | first_change | ms | -11.81, -13.11, -9.644, -14.62 | -12.46 |
