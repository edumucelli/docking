# Paired benchmark experiment

Host **third**, topic **hover**. Baseline `4b48b202547b7086dd6c3306a9ef386a0d37fdc2` and candidate `fa5bcda4dc2694012c5042b33357eac3980b668a`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | 8.208, -5.766, 5.736, -3.378 | 1.179 |
| native | autohide.reveal | small | first_dock_pixels | ms | -11.1, 0.1077, -1.845, -11.15 | -6.472 |
| native | hover.continuous | busy | capture_interval | ms | 0.1688, 0.2162, 0.5225, -0.1798 | 0.1925 |
| native | hover.continuous | busy | first_tracked_motion | ms | -11.02, -23.77, -15.75, -10.26 | -13.39 |
| native | hover.continuous | busy | input_interval | ms | 0.000448, 0.002279, -0.003388, 0.003907 | 0.001364 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | -6.782, -2.655, 5.075, -7.836 | -4.719 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | 4.897, -3.092, 5.319, 8.973 | 5.108 |
| native | hover.continuous | small | capture_interval | ms | -0.05802, -0.1184, 0.2089, 0.425 | 0.07544 |
| native | hover.continuous | small | first_tracked_motion | ms | -18.96, -17.11, -20.2, -25.85 | -19.58 |
| native | hover.continuous | small | input_interval | ms | 0.001057, 0.004675, -0.005668, 0.003272 | 0.002164 |
| native | hover.continuous | small | longest_gap_while_moving | ms | -7.367, -8.968, 8.844, -11.69 | -8.167 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | 28.47, 4.789, 5.547, 14.14 | 9.844 |
| native | hover.sweep | busy | capture_interval | ms | -0.5257, 0.5067, -1.024, 0.6824 | -0.009514 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 0, 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | 2.979, -0.998, 3.566, 1.035 | 2.007 |
| native | hover.sweep | busy | visible_changes | count | -1, 0, 3, 1 | 0.5 |
| native | hover.sweep | busy | visible_gap | ms | -0.2355, 0.529, -1.224, 0.3922 | 0.07837 |
| native | hover.sweep | small | capture_interval | ms | -1.304, 0.1095, -0.265, 0.308 | -0.07774 |
| native | hover.sweep | small | gaps_over_budget | count | 1, 1, 1, 0 | 1 |
| native | hover.sweep | small | longest_visible_gap | ms | 3.495, 2.788, 9.471, -7.861 | 3.141 |
| native | hover.sweep | small | visible_changes | count | -1, 0, 0, 4 | 0 |
| native | hover.sweep | small | visible_gap | ms | -0.6221, 0.1468, -0.3943, -0.2168 | -0.3056 |
| native | hover.zoom | busy | first_change | ms | -16.1, -12.95, -16.11, -14.45 | -15.28 |
| native | hover.zoom | small | first_change | ms | -15.34, -18.7, -18.01, -18.58 | -18.29 |
