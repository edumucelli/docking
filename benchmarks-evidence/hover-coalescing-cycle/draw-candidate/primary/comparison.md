# Paired benchmark experiment

Host **primary**, topic **hover**. Baseline `2e27cbc17f74657c6e15a7de925dd227a499f50f` and candidate `2f472318839111f3b1ac00f58b8154814f0f017d`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | 1.988, -16.69, 4.855, -23.72 | -7.35 |
| native | autohide.reveal | small | first_dock_pixels | ms | 15.77, -1.239, -8.762, 3.737 | 1.249 |
| native | hover.continuous | busy | capture_interval | ms | 0.1104, 0.1153, 0.07692, -0.03957 | 0.09367 |
| native | hover.continuous | busy | first_tracked_motion | ms | -22.87, -11.92, -19.23, -17.65 | -18.44 |
| native | hover.continuous | busy | input_interval | ms | 0.02576, 0.007199, -1.1e-05, 0.008104 | 0.007651 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | -2.349, -8.334, 5.577, -1.715 | -2.032 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | 8.047, 11.9, 11.41, 21.32 | 11.65 |
| native | hover.continuous | small | capture_interval | ms | 0.004282, 0.04561, -0.5283, 0.01207 | 0.008174 |
| native | hover.continuous | small | first_tracked_motion | ms | -2.551, -22.6, -11.12, -21.31 | -16.22 |
| native | hover.continuous | small | input_interval | ms | -0.001226, -5e-05, 0.000151, -0.001347 | -0.000638 |
| native | hover.continuous | small | longest_gap_while_moving | ms | 2.753, -1.382, 1.509, 0.2916 | 0.9002 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | 17.43, 21.01, 6.003, 2.149 | 11.72 |
| native | hover.sweep | busy | capture_interval | ms | -1.297, 1.308, 0.979, -0.4059 | 0.2866 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 0, 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | -0.5764, 0.8632, -5.144, -1.238 | -0.9073 |
| native | hover.sweep | busy | visible_changes | count | 1, -1, 1, 5 | 1 |
| native | hover.sweep | busy | visible_gap | ms | -1.333, 1.375, 0.7473, -0.667 | 0.04017 |
| native | hover.sweep | small | capture_interval | ms | -0.07062, -0.1564, 0.2391, 0.0112 | -0.02971 |
| native | hover.sweep | small | gaps_over_budget | count | 0, 0, 0, 0 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | 1.229, 1.79, -0.9901, -0.7603 | 0.2345 |
| native | hover.sweep | small | visible_changes | count | 0, -1, 0, 0 | 0 |
| native | hover.sweep | small | visible_gap | ms | 0.4582, -2.228, -0.9971, 1.011 | -0.2695 |
| native | hover.zoom | busy | first_change | ms | -24.76, -12.48, -14.34, -15.1 | -14.72 |
| native | hover.zoom | small | first_change | ms | -12.3, -13.84, -13.62, -13.1 | -13.36 |
