# Paired benchmark experiment

Host **secondary**, topic **hover**. Baseline `2e27cbc17f74657c6e15a7de925dd227a499f50f` and candidate `2f472318839111f3b1ac00f58b8154814f0f017d`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | 5.373, -5.421, 13.51, -4.933 | 0.2198 |
| native | autohide.reveal | small | first_dock_pixels | ms | -4.328, 11.27, 7.878, 22.57 | 9.575 |
| native | hover.continuous | busy | capture_interval | ms | -0.05511, -0.1146, -0.118, -0.1411 | -0.1163 |
| native | hover.continuous | busy | first_tracked_motion | ms | -10.91, -10.89, -20.2, -10.17 | -10.9 |
| native | hover.continuous | busy | input_interval | ms | -0.003183, -0.000268, -0.003722, -0.00288 | -0.003031 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | -10.72, 9.635, 14.56, 7.716 | 8.676 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | -13.88, -8.282, 8.679, -5.715 | -6.998 |
| native | hover.continuous | small | capture_interval | ms | 0.3619, 0.09485, -0.1228, -0.1322 | -0.01399 |
| native | hover.continuous | small | first_tracked_motion | ms | 4.959, -26.1, -36.72, 10.77 | -10.57 |
| native | hover.continuous | small | input_interval | ms | 0.001811, 0.000259, -0.001182, -0.004359 | -0.0004615 |
| native | hover.continuous | small | longest_gap_while_moving | ms | -0.8999, 11.12, -23.05, 22.55 | 5.109 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | 6.729, 0.3005, -3.02, -16.94 | -1.36 |
| native | hover.sweep | busy | capture_interval | ms | 0.03632, -0.5011, -0.1546, -0.3936 | -0.2741 |
| native | hover.sweep | busy | gaps_over_budget | count | 1, 0, 1, -1 | 0.5 |
| native | hover.sweep | busy | longest_visible_gap | ms | 14.21, -4.484, 14.38, -11.94 | 4.864 |
| native | hover.sweep | busy | visible_changes | count | 1, -2, 4, 4 | 2.5 |
| native | hover.sweep | busy | visible_gap | ms | -0.5756, 0.5803, -0.4418, -0.3221 | -0.382 |
| native | hover.sweep | small | capture_interval | ms | -0.1564, -0.1282, 1.124, 0.07486 | -0.02666 |
| native | hover.sweep | small | gaps_over_budget | count | -1, 1, 1, 1 | 1 |
| native | hover.sweep | small | longest_visible_gap | ms | -14.06, 9.868, 10.64, 10.23 | 10.05 |
| native | hover.sweep | small | visible_changes | count | -1, -1, -1, 0 | -1 |
| native | hover.sweep | small | visible_gap | ms | 1.051, 1.17, 0.7124, 1.106 | 1.078 |
| native | hover.zoom | busy | first_change | ms | 10.82, -29.54, -44.68, 33.18 | -9.361 |
| native | hover.zoom | small | first_change | ms | -51.58, -18.2, 4.589, 10.06 | -6.807 |
