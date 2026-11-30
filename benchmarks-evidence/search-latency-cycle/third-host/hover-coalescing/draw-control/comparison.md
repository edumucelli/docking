# Paired benchmark experiment

Host **third**, topic **hover**. Baseline `2e27cbc17f74657c6e15a7de925dd227a499f50f` and candidate `2e27cbc17f74657c6e15a7de925dd227a499f50f`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | 1.93, -3.097, 2.022, 15 | 1.976 |
| native | autohide.reveal | small | first_dock_pixels | ms | 16.12, 0.7928, -26.38, -12.78 | -5.993 |
| native | hover.continuous | busy | capture_interval | ms | -0.01911, -0.07676, 0.1096, 0.2544 | 0.04523 |
| native | hover.continuous | busy | first_tracked_motion | ms | 2.788, -4.974, -10.63, -14.3 | -7.802 |
| native | hover.continuous | busy | input_interval | ms | 0.002922, 0.0124, -0.005013, 0.000671 | 0.001797 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | -2.605, 26.92, 29.22, 10.41 | 18.67 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | 6.809, -4.668, 2.054, -12.54 | -1.307 |
| native | hover.continuous | small | capture_interval | ms | 0.6408, 0.01703, -0.9853, 0.369 | 0.193 |
| native | hover.continuous | small | first_tracked_motion | ms | -12.46, -14.91, -2.794, -9.64 | -11.05 |
| native | hover.continuous | small | input_interval | ms | -0.01371, -0.00655, -0.004, -0.01006 | -0.008304 |
| native | hover.continuous | small | longest_gap_while_moving | ms | 33.34, -24.53, -12.4, -0.5022 | -6.453 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | -18.47, 15.46, -7.367, -11.88 | -9.625 |
| native | hover.sweep | busy | capture_interval | ms | 1.184, -0.2477, -0.5385, 1.097 | 0.4246 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 0, 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | 7.671, -3.288, -4, -1.35 | -2.319 |
| native | hover.sweep | busy | visible_changes | count | -5, 2, -1, -2 | -1.5 |
| native | hover.sweep | busy | visible_gap | ms | 1.514, -0.5317, 0.07443, 1.118 | 0.5963 |
| native | hover.sweep | small | capture_interval | ms | 3.112, -0.5648, 0.52, 0.7101 | 0.6151 |
| native | hover.sweep | small | gaps_over_budget | count | -1, 0, 1, 0 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | -9.439, 2.929, 13.94, 9.168 | 6.049 |
| native | hover.sweep | small | visible_changes | count | -1, 2, -4, 0 | -0.5 |
| native | hover.sweep | small | visible_gap | ms | 1.166, -0.0516, 1.114, 0.4777 | 0.7959 |
| native | hover.zoom | busy | first_change | ms | -4.749, 0.03178, -4.412, -3.784 | -4.098 |
| native | hover.zoom | small | first_change | ms | 6.694, -8.226, 16.23, 5.851 | 6.273 |
