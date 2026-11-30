# Paired benchmark experiment

Host **secondary**, topic **hover**. Baseline `4b48b202547b7086dd6c3306a9ef386a0d37fdc2` and candidate `d754725bcc2da3868eef358aa73178a10d3b1c7d`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | 2.03, -3.665, 3.201, 8.341 | 2.616 |
| native | autohide.reveal | small | first_dock_pixels | ms | 6.284, 5.302, 5.004, -8.261 | 5.153 |
| native | hover.continuous | busy | capture_interval | ms | -0.008761, 0.1884, 0.2241, 0.03282 | 0.1106 |
| native | hover.continuous | busy | first_tracked_motion | ms | -18.23, -17.21, -16.18, -31.68 | -17.72 |
| native | hover.continuous | busy | input_interval | ms | 0.001715, 0.000532, 0.001314, -0.000155 | 0.000923 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | 2.83, -33.65, -1.813, -10.55 | -6.183 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | -4.569, -4.544, -10.32, -14.06 | -7.443 |
| native | hover.continuous | small | capture_interval | ms | -0.4082, 0.1498, 0.0734, -0.2249 | -0.07573 |
| native | hover.continuous | small | first_tracked_motion | ms | -19.91, -10.71, -10.54, -14.11 | -12.41 |
| native | hover.continuous | small | input_interval | ms | -0.000121, 9.9e-05, 0.000977, 4.6e-05 | 7.25e-05 |
| native | hover.continuous | small | longest_gap_while_moving | ms | -16.77, -26.57, -2.399, -15.66 | -16.22 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | -15.54, -24.83, -4.635, -26.84 | -20.18 |
| native | hover.sweep | busy | capture_interval | ms | -0.3434, 0.439, -0.2219, -0.5272 | -0.2826 |
| native | hover.sweep | busy | gaps_over_budget | count | 1, 1, 0, -2 | 0.5 |
| native | hover.sweep | busy | longest_visible_gap | ms | 10.27, 9.717, 7.368, -16.7 | 8.542 |
| native | hover.sweep | busy | visible_changes | count | -2, 2, -1, 1 | 0 |
| native | hover.sweep | busy | visible_gap | ms | -0.3786, 0.1278, -0.4552, -0.7619 | -0.4169 |
| native | hover.sweep | small | capture_interval | ms | -0.7057, 0.04237, 0.2585, -0.1136 | -0.03562 |
| native | hover.sweep | small | gaps_over_budget | count | 0, 0, 0, -1 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | -4.445, -3.407, 1.439, -5.593 | -3.926 |
| native | hover.sweep | small | visible_changes | count | 1, 0, 0, 2 | 0.5 |
| native | hover.sweep | small | visible_gap | ms | 0.2586, -0.8949, 2.712, -1.986 | -0.3182 |
| native | hover.zoom | busy | first_change | ms | -10.46, -22.95, -7.634, -52.69 | -16.7 |
| native | hover.zoom | small | first_change | ms | -12.77, -9.47, -15.73, -10.68 | -11.73 |
