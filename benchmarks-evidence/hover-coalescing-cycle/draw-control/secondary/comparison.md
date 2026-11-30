# Paired benchmark experiment

Host **secondary**, topic **hover**. Baseline `2e27cbc17f74657c6e15a7de925dd227a499f50f` and candidate `2e27cbc17f74657c6e15a7de925dd227a499f50f`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | 11.45, -54.34, -3.93, -16.18 | -10.05 |
| native | autohide.reveal | small | first_dock_pixels | ms | 4.229, -33.55, -19.54, -13.31 | -16.42 |
| native | hover.continuous | busy | capture_interval | ms | 0.4882, 0.103, -0.2332, -0.02679 | 0.03808 |
| native | hover.continuous | busy | first_tracked_motion | ms | 0.4342, -8.903, -15.87, 1.261 | -4.234 |
| native | hover.continuous | busy | input_interval | ms | -0.000629, -0.001622, -0.003259, 0.003282 | -0.001125 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | -15.47, 11.26, -27.88, -37.35 | -21.68 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | 3.11, -23.39, -18.9, 1.469 | -8.717 |
| native | hover.continuous | small | capture_interval | ms | -0.1793, -0.4793, 0.1746, -0.07077 | -0.125 |
| native | hover.continuous | small | first_tracked_motion | ms | -1.176, -12.61, -0.00961, -3.377 | -2.276 |
| native | hover.continuous | small | input_interval | ms | 0.000622, 0.002724, -0.000907, -0.001201 | -0.0001425 |
| native | hover.continuous | small | longest_gap_while_moving | ms | 17.71, -7.806, -0.9459, 0.3942 | -0.2759 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | 6.493, -18.68, -3.985, -18.76 | -11.33 |
| native | hover.sweep | busy | capture_interval | ms | -0.2618, -0.2441, -0.1263, 0.08568 | -0.1852 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 1, 0, -1 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | -0.8331, 13.4, 1.154, -33.54 | 0.1607 |
| native | hover.sweep | busy | visible_changes | count | 3, -2, -1, 4 | 1 |
| native | hover.sweep | busy | visible_gap | ms | -0.2722, -0.07267, -0.06381, -0.9089 | -0.1724 |
| native | hover.sweep | small | capture_interval | ms | 0.1155, 0.207, -0.1599, -0.3405 | -0.02217 |
| native | hover.sweep | small | gaps_over_budget | count | -3, 1, 0, 0 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | -11.76, 11.32, -2.296, -1.228 | -1.762 |
| native | hover.sweep | small | visible_changes | count | 5, 0, 2, -1 | 1 |
| native | hover.sweep | small | visible_gap | ms | -4.995, 1.436, -5.879, -0.9079 | -2.951 |
| native | hover.zoom | busy | first_change | ms | -17, 0.09746, -34.85, -0.3153 | -8.659 |
| native | hover.zoom | small | first_change | ms | -44.61, 3.227, 1.348, -7.663 | -3.157 |
