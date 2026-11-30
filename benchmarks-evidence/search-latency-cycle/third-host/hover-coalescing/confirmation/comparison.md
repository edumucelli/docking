# Paired benchmark experiment

Host **third**, topic **hover**. Baseline `4b48b202547b7086dd6c3306a9ef386a0d37fdc2` and candidate `fa5bcda4dc2694012c5042b33357eac3980b668a`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | 15, -2.774, 1.056, 0.6063 | 0.8309 |
| native | autohide.reveal | small | first_dock_pixels | ms | -18.75, 1.754, -7.569, 2.87 | -2.908 |
| native | hover.continuous | busy | capture_interval | ms | 0.3371, -0.5127, -0.0322, 0.05612 | 0.01196 |
| native | hover.continuous | busy | first_tracked_motion | ms | -13.03, -12.42, -9.902, -12.74 | -12.58 |
| native | hover.continuous | busy | input_interval | ms | -0.007636, -0.000122, 0.003998, -0.000789 | -0.0004555 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | -9.599, 0.04912, -2.455, 5.907 | -1.203 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | -9.866, 4.972, -0.149, -9.928 | -5.008 |
| native | hover.continuous | small | capture_interval | ms | -0.06244, 0.06781, 0.01707, -0.08914 | -0.02269 |
| native | hover.continuous | small | first_tracked_motion | ms | -9.527, -19.57, -17, -10.51 | -13.75 |
| native | hover.continuous | small | input_interval | ms | -0.000666, -0.00652, 0.001409, -0.004093 | -0.00238 |
| native | hover.continuous | small | longest_gap_while_moving | ms | -9.904, -0.1372, 4.897, -1.308 | -0.7226 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | -5.984, -11.61, -5.477, 13.06 | -5.731 |
| native | hover.sweep | busy | capture_interval | ms | 0.1045, 0.2181, -0.4129, 0.08262 | 0.09358 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 0, 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | 7.446, -2.53, -3.063, 0.9316 | -0.7991 |
| native | hover.sweep | busy | visible_changes | count | 1, 1, 3, -4 | 1 |
| native | hover.sweep | busy | visible_gap | ms | 0.1137, 0.1232, -0.3209, 0.1519 | 0.1184 |
| native | hover.sweep | small | capture_interval | ms | -0.3561, 0.8685, -0.1844, 0.5619 | 0.1888 |
| native | hover.sweep | small | gaps_over_budget | count | 0, -1, -1, 0 | -0.5 |
| native | hover.sweep | small | longest_visible_gap | ms | 4.869, -11.92, -6.636, 3.198 | -1.719 |
| native | hover.sweep | small | visible_changes | count | -1, 1, -1, 0 | -0.5 |
| native | hover.sweep | small | visible_gap | ms | -0.7833, 0.5585, 0.2852, 0.6766 | 0.4219 |
| native | hover.zoom | busy | first_change | ms | -16.17, -24.81, -20.04, -19.44 | -19.74 |
| native | hover.zoom | small | first_change | ms | -15.56, -15.36, -25.62, -14.8 | -15.46 |
