# Paired benchmark experiment

Host **secondary**, topic **hover**. Baseline `4b48b202547b7086dd6c3306a9ef386a0d37fdc2` and candidate `4b48b202547b7086dd6c3306a9ef386a0d37fdc2`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | 3.506, -11.77, 3.254, 2.14 | 2.697 |
| native | autohide.reveal | small | first_dock_pixels | ms | -9.605, -7.018, 9.018, 7.414 | 0.1978 |
| native | hover.continuous | busy | capture_interval | ms | -0.0152, 0.1968, 0.1031, 0.2038 | 0.1499 |
| native | hover.continuous | busy | first_tracked_motion | ms | -7.738, -11.24, 7.979, 7.035 | -0.3516 |
| native | hover.continuous | busy | input_interval | ms | 0.00253, -0.000471, -0.000377, 8.6e-05 | -0.0001455 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | -9.27, 23.05, 16.85, -3.283 | 6.781 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | -2.931, 15.33, -29.25, 10.45 | 3.76 |
| native | hover.continuous | small | capture_interval | ms | 0.001345, 0.07682, 0.2169, 0.3728 | 0.1469 |
| native | hover.continuous | small | first_tracked_motion | ms | -7.939, -1.18, 0.745, 15.78 | -0.2174 |
| native | hover.continuous | small | input_interval | ms | 0.001205, -0.000773, 0.000602, 0.001814 | 0.0009035 |
| native | hover.continuous | small | longest_gap_while_moving | ms | -11.98, 5.979, -6.133, -8.278 | -7.205 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | 9.817, -17.74, 1.651, 15.03 | 5.734 |
| native | hover.sweep | busy | capture_interval | ms | 0.0506, 0.1917, 0.7658, 0.1247 | 0.1582 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 1, 1, 1 | 1 |
| native | hover.sweep | busy | longest_visible_gap | ms | 5.965, 11.27, 16.32, 15.59 | 13.43 |
| native | hover.sweep | busy | visible_changes | count | -3, -2, -3, -5 | -3 |
| native | hover.sweep | busy | visible_gap | ms | 0.7068, 0.3621, 1.299, 0.3745 | 0.5407 |
| native | hover.sweep | small | capture_interval | ms | -0.5439, 0.3525, 0.2889, 0.02869 | 0.1588 |
| native | hover.sweep | small | gaps_over_budget | count | -1, 0, 0, 1 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | -5.193, 0.2137, -0.8062, 11.67 | -0.2963 |
| native | hover.sweep | small | visible_changes | count | 1, -1, 0, 1 | 0.5 |
| native | hover.sweep | small | visible_gap | ms | 0.8596, 0.3417, -3.328, 3.063 | 0.6006 |
| native | hover.zoom | busy | first_change | ms | 5.215, -32.36, 10.88, -0.4051 | 2.405 |
| native | hover.zoom | small | first_change | ms | -6.444, -5.259, 25.56, -0.448 | -2.854 |
