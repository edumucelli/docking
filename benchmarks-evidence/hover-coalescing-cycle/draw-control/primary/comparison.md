# Paired benchmark experiment

Host **primary**, topic **hover**. Baseline `2e27cbc17f74657c6e15a7de925dd227a499f50f` and candidate `2e27cbc17f74657c6e15a7de925dd227a499f50f`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | -25.67, -3.756, 3.374, 6.92 | -0.1914 |
| native | autohide.reveal | small | first_dock_pixels | ms | 0.1691, -20.63, -1.374, -10.77 | -6.072 |
| native | hover.continuous | busy | capture_interval | ms | 0.3088, 0.2714, -0.2487, 0.05677 | 0.1641 |
| native | hover.continuous | busy | first_tracked_motion | ms | -0.5261, -11.25, 4.611, 10.53 | 2.043 |
| native | hover.continuous | busy | input_interval | ms | 0.001591, -0.01012, -0.000829, 0.005711 | 0.000381 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | 1.729, 5.858, 9.155, 10.58 | 7.506 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | 15.13, -5.113, -15.37, 14.83 | 4.857 |
| native | hover.continuous | small | capture_interval | ms | 0.1561, 0.05768, -0.3753, 0.2189 | 0.1069 |
| native | hover.continuous | small | first_tracked_motion | ms | 0.1292, 7.443, -1.791, -9.594 | -0.8311 |
| native | hover.continuous | small | input_interval | ms | -0.004338, -0.004025, 0.002718, -0.000267 | -0.002146 |
| native | hover.continuous | small | longest_gap_while_moving | ms | 9.529, 11.19, -1.069, -4.737 | 4.23 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | 9.726, 0.8117, -0.09427, -6.472 | 0.3587 |
| native | hover.sweep | busy | capture_interval | ms | 0.5355, 1.447, -1.336, -0.7163 | -0.09039 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 0, 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | 1.213, -12.8, 3.581, -5.206 | -1.997 |
| native | hover.sweep | busy | visible_changes | count | -4, 1, 2, 1 | 1 |
| native | hover.sweep | busy | visible_gap | ms | 1.426, 1.669, -1.883, -0.9731 | 0.2267 |
| native | hover.sweep | small | capture_interval | ms | -0.2436, -0.1525, 1.025, 0.5054 | 0.1764 |
| native | hover.sweep | small | gaps_over_budget | count | 0, -1, 0, 0 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | -0.1805, 0.5044, 2.013, 0.8523 | 0.6783 |
| native | hover.sweep | small | visible_changes | count | -1, 1, 2, 2 | 1.5 |
| native | hover.sweep | small | visible_gap | ms | -0.5526, 1.464, 3.23, 2.148 | 1.806 |
| native | hover.zoom | busy | first_change | ms | 2.947, 2.264, 3.254, 1.725 | 2.605 |
| native | hover.zoom | small | first_change | ms | 1.012, -2.551, -1.866, -8.464 | -2.208 |
