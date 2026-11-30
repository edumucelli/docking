# Paired benchmark experiment

Host **primary**, topic **hover**. Baseline `4b48b202547b7086dd6c3306a9ef386a0d37fdc2` and candidate `fa5bcda4dc2694012c5042b33357eac3980b668a`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | 1.402, -0.2065, -6.929, -0.4302 | -0.3183 |
| native | autohide.reveal | small | first_dock_pixels | ms | -5.187, 0.8718, 4.094, -0.08789 | 0.392 |
| native | hover.continuous | busy | capture_interval | ms | 0.1857, 0.1066, -0.2338, -0.4202 | -0.06363 |
| native | hover.continuous | busy | first_tracked_motion | ms | -19.32, -11.69, -21.89, -13.69 | -16.5 |
| native | hover.continuous | busy | input_interval | ms | 0.001545, -0.000692, 0.001607, 0.001392 | 0.001468 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | -1.33, -2.967, 0.2353, 0.1188 | -0.6056 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | 6.979, -1.069, -7.066, -4.851 | -2.96 |
| native | hover.continuous | small | capture_interval | ms | 0.08221, 0.0898, 0.1166, -0.06466 | 0.086 |
| native | hover.continuous | small | first_tracked_motion | ms | -12.81, -18.57, -15.17, -15.99 | -15.58 |
| native | hover.continuous | small | input_interval | ms | 0.000222, -0.002939, 0.001677, -0.000628 | -0.000203 |
| native | hover.continuous | small | longest_gap_while_moving | ms | 3.122, -1.066, 0.7354, -1.742 | -0.1654 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | 2.152, 14.65, -8.857, 3.598 | 2.875 |
| native | hover.sweep | busy | capture_interval | ms | 0.09701, 0.3577, -0.7287, -0.2523 | -0.07764 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 0, 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | -0.5103, -0.5156, -0.7628, 0.7547 | -0.5129 |
| native | hover.sweep | busy | visible_changes | count | 0, 1, 0, 1 | 0.5 |
| native | hover.sweep | busy | visible_gap | ms | 0.2006, 0.2392, -0.6824, 0.02783 | 0.1142 |
| native | hover.sweep | small | capture_interval | ms | 0.1272, 0.4459, 0.009546, -1.169 | 0.06835 |
| native | hover.sweep | small | gaps_over_budget | count | 0, 0, 0, -1 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | 1.82, -4.917, -2.65, -0.3973 | -1.524 |
| native | hover.sweep | small | visible_changes | count | 0, 1, 1, -1 | 0.5 |
| native | hover.sweep | small | visible_gap | ms | 0.1528, 1.469, -0.35, -1.364 | -0.09857 |
| native | hover.zoom | busy | first_change | ms | -13.2, -11.37, -13.85, -24.83 | -13.53 |
| native | hover.zoom | small | first_change | ms | -13.88, -14.23, -12.71, -11.23 | -13.29 |
