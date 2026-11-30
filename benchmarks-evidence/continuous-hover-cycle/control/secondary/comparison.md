# Paired benchmark experiment

Host **secondary**, topic **hover**. Baseline `4b48b202547b7086dd6c3306a9ef386a0d37fdc2` and candidate `4b48b202547b7086dd6c3306a9ef386a0d37fdc2`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | 1.627, 0.2376, -4.439, 20.17 | 0.9323 |
| native | autohide.reveal | small | first_dock_pixels | ms | -8.643, 1.892, 7.071, 8.575 | 4.482 |
| native | hover.continuous | busy | capture_interval | ms | 0.008465, 0.00406, -0.1687, -0.07409 | -0.03502 |
| native | hover.continuous | busy | first_tracked_motion | ms | -0.8246, -0.08206, 7.272, 12.56 | 3.595 |
| native | hover.continuous | busy | input_interval | ms | 0.001074, 0.000283, 0.001071, 0.000457 | 0.000764 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | 0.5463, 8.212, -17.85, 1.644 | 1.095 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | -7.848, -11.73, -19.56, -19.37 | -15.55 |
| native | hover.continuous | small | capture_interval | ms | 0.2533, 0.06815, 0.08623, -0.009457 | 0.07719 |
| native | hover.continuous | small | first_tracked_motion | ms | 0.4388, 1.76, 0.341, 0.4532 | 0.446 |
| native | hover.continuous | small | input_interval | ms | -0.001986, 0.000201, -0.000351, -0.001179 | -0.000765 |
| native | hover.continuous | small | longest_gap_while_moving | ms | 2.958, 1.507, 4.93, 0.9715 | 2.232 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | 1.805, 2.146, -2.642, 0.07641 | 0.9406 |
| native | hover.sweep | busy | capture_interval | ms | -0.1732, 0.4188, 0.3428, 0.3679 | 0.3553 |
| native | hover.sweep | busy | gaps_over_budget | count | -1, 0, 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | -3.486, 2.733, 3.885, 1.439 | 2.086 |
| native | hover.sweep | busy | visible_changes | count | 3, -3, -5, -1 | -2 |
| native | hover.sweep | busy | visible_gap | ms | -0.5937, 0.8537, 0.797, 0.2057 | 0.5013 |
| native | hover.sweep | small | capture_interval | ms | -0.08624, 0.5994, 0.01079, -0.1259 | -0.03772 |
| native | hover.sweep | small | gaps_over_budget | count | 0, 0, 2, 0 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | 4.085, 1.797, 15.01, -1.397 | 2.941 |
| native | hover.sweep | small | visible_changes | count | 2, 0, -1, 1 | 0.5 |
| native | hover.sweep | small | visible_gap | ms | 0.714, 0.4155, 1.155, -0.8509 | 0.5648 |
| native | hover.zoom | busy | first_change | ms | 13.91, 18.83, 6.427, -0.329 | 10.17 |
| native | hover.zoom | small | first_change | ms | -28.28, 2.444, 2.069, -0.08534 | 0.9919 |
