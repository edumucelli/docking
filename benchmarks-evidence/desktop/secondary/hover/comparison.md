# Paired benchmark experiment

Host **secondary**, topic **hover**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `6d11558864f6e84c0a636e7dd30882726566f7b3`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | cairo.rebuild_hover_sweep.20items.2x |  | mean | ms | 7.313, -0.7426, 1.37 | 1.37 |
| component | cairo.rebuild_hover_sweep.6items.1x |  | mean | ms | 3.02, 1.943, -1.341 | 1.943 |
| component | cairo.warm_hover_sweep.20items.2x |  | mean | ms | 10.65, 3.542, 1.109 | 3.542 |
| component | cairo.warm_hover_sweep.6items.1x |  | mean | ms | 2.284, 0.7783, 0.3405 | 0.7783 |
| component | geometry.hover_sweep.20items.2x |  | mean | ms | 2.069, -0.7588, -1.456 | -0.7588 |
| component | geometry.hover_sweep.6items.1x |  | mean | ms | 0.9392, 0.2377, 0.1756 | 0.2377 |
| native | autohide.reveal | busy | first_dock_pixels | ms | 5.657, -9.226, 5.502 | 5.502 |
| native | autohide.reveal | small | first_dock_pixels | ms | 8.936, -5.413, 14.81 | 8.936 |
| native | hover.continuous | busy | capture_interval | ms | -0.4902, -0.1937, 1.712 | -0.1937 |
| native | hover.continuous | busy | first_tracked_motion | ms | -1.704, -3.469, 11.72 | -1.704 |
| native | hover.continuous | busy | input_interval | ms | -0.000378, -0.001065, 0.001021 | -0.000378 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | -2.687, -3.623, -5.649 | -3.623 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | 4.039, -11.29, -3.285 | -3.285 |
| native | hover.continuous | small | capture_interval | ms | -0.09497, -0.4151, 1.026 | -0.09497 |
| native | hover.continuous | small | first_tracked_motion | ms | -0.3018, -7.84, 7.831 | -0.3018 |
| native | hover.continuous | small | input_interval | ms | -0.002724, -0.001683, 0.001067 | -0.001683 |
| native | hover.continuous | small | longest_gap_while_moving | ms | -1.868, -5.542, -0.3407 | -1.868 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | -2.218, 5.854, 12.03 | 5.854 |
| native | hover.sweep | busy | capture_interval | ms | -0.03944, -2.032, 5.819 | -0.03944 |
| native | hover.sweep | busy | gaps_over_budget | count | -1, 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | -5.129, 0.8236, 0.4675 | 0.4675 |
| native | hover.sweep | busy | visible_changes | count | 1, 4, -8 | 1 |
| native | hover.sweep | busy | visible_gap | ms | -0.1945, -2.087, 6.054 | -0.1945 |
| native | hover.sweep | small | capture_interval | ms | -0.7076, -1.022, 3.836 | -0.7076 |
| native | hover.sweep | small | gaps_over_budget | count | -1, 0, 1 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | -3.169, 1.682, 5.549 | 1.682 |
| native | hover.sweep | small | visible_changes | count | 2, 0, -3 | 0 |
| native | hover.sweep | small | visible_gap | ms | -0.07719, 0.01744, 1.76 | 0.01744 |
| native | hover.zoom | busy | first_change | ms | 12.43, -6.187, -19.84 | -6.187 |
| native | hover.zoom | small | first_change | ms | -0.27, 3.56, 7.132 | 3.56 |
