# Paired benchmark experiment

Host **primary**, topic **hover**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `6d11558864f6e84c0a636e7dd30882726566f7b3`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | cairo.rebuild_hover_sweep.20items.2x |  | mean | ms | -0.7017, -0.7884, -1.306 | -0.7884 |
| component | cairo.rebuild_hover_sweep.6items.1x |  | mean | ms | -0.4773, 0.149, 0.3403 | 0.149 |
| component | cairo.warm_hover_sweep.20items.2x |  | mean | ms | -1.548, -0.5324, 0.8803 | -0.5324 |
| component | cairo.warm_hover_sweep.6items.1x |  | mean | ms | -0.324, -0.3352, -0.2611 | -0.324 |
| component | geometry.hover_sweep.20items.2x |  | mean | ms | -0.1053, -0.1821, -0.1211 | -0.1211 |
| component | geometry.hover_sweep.6items.1x |  | mean | ms | -0.5807, -0.09129, -0.1919 | -0.1919 |
| native | autohide.reveal | busy | first_dock_pixels | ms | -1.82, -2.131, 2.269 | -1.82 |
| native | autohide.reveal | small | first_dock_pixels | ms | -4.526, 3.492, 3.015 | 3.015 |
| native | hover.continuous | busy | capture_interval | ms | -0.1393, 0.05509, 0.08397 | 0.05509 |
| native | hover.continuous | busy | first_tracked_motion | ms | 0.5989, 1.637, 1.583 | 1.583 |
| native | hover.continuous | busy | input_interval | ms | -0.001209, 0.0004, -0.002431 | -0.001209 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | 0.9019, 1.908, -9.837 | 0.9019 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | -5.22, 9.687, 17.48 | 9.687 |
| native | hover.continuous | small | capture_interval | ms | -0.1126, 0.04579, -0.1116 | -0.1116 |
| native | hover.continuous | small | first_tracked_motion | ms | -0.7548, 0.2695, -1.916 | -0.7548 |
| native | hover.continuous | small | input_interval | ms | 0.005129, -0.003824, -0.00072 | -0.00072 |
| native | hover.continuous | small | longest_gap_while_moving | ms | 0.9252, 2.813, 1.646 | 1.646 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | 2.883, 3.316, -8.289 | 2.883 |
| native | hover.sweep | busy | capture_interval | ms | -0.1287, -0.08461, 0.08864 | -0.08461 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | 1.6, 0.07811, 0.591 | 0.591 |
| native | hover.sweep | busy | visible_changes | count | 0, 2, -2 | 0 |
| native | hover.sweep | busy | visible_gap | ms | -0.01308, -0.2374, 0.1249 | -0.01308 |
| native | hover.sweep | small | capture_interval | ms | 0.1107, -0.03205, -0.2926 | -0.03205 |
| native | hover.sweep | small | gaps_over_budget | count | 0, 0, 0 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | -0.6021, 1.543, -2.585 | -0.6021 |
| native | hover.sweep | small | visible_changes | count | -1, 0, 1 | 0 |
| native | hover.sweep | small | visible_gap | ms | 0.717, -0.1613, -0.08565 | -0.08565 |
| native | hover.zoom | busy | first_change | ms | -2.37, 1.477, 1.999 | 1.477 |
| native | hover.zoom | small | first_change | ms | -1.619, -1.949, 0.6567 | -1.619 |
