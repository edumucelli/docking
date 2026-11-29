# Paired benchmark experiment

Host **primary**, topic **hover**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `013d1fc891a4bb91990a082c8df11b62caa80177`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | cairo.rebuild_hover_sweep.20items.2x |  | mean | ms | 0.1437, 0.3349 | 0.2393 |
| component | cairo.rebuild_hover_sweep.6items.1x |  | mean | ms | -0.3886, -0.02468 | -0.2067 |
| component | cairo.warm_hover_sweep.20items.2x |  | mean | ms | 0.3521, -0.2365 | 0.05781 |
| component | cairo.warm_hover_sweep.6items.1x |  | mean | ms | -0.4917, -0.4321 | -0.4619 |
| component | geometry.hover_sweep.20items.2x |  | mean | ms | 0.07022, 0.07666 | 0.07344 |
| component | geometry.hover_sweep.6items.1x |  | mean | ms | 0.02617, 0.1255 | 0.07584 |
| native | autohide.reveal | busy | first_dock_pixels | ms | 2.375, 0.5827 | 1.479 |
| native | autohide.reveal | small | first_dock_pixels | ms | 1.607, 13.79 | 7.698 |
| native | hover.continuous | busy | capture_interval | ms | -0.06957, 0.1346 | 0.03252 |
| native | hover.continuous | busy | first_tracked_motion | ms | -0.4384, 1.23 | 0.396 |
| native | hover.continuous | busy | input_interval | ms | -0.003282, -0.000884 | -0.002083 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | 0.4642, 1.396 | 0.9302 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | 3.206, -8.461 | -2.627 |
| native | hover.continuous | small | capture_interval | ms | -0.03682, -0.05019 | -0.0435 |
| native | hover.continuous | small | first_tracked_motion | ms | -2.103, -0.1042 | -1.104 |
| native | hover.continuous | small | input_interval | ms | 0.002481, -0.000188 | 0.001146 |
| native | hover.continuous | small | longest_gap_while_moving | ms | -1.209, 1.084 | -0.06231 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | 16.26, -16.6 | -0.1678 |
| native | hover.sweep | busy | capture_interval | ms | -0.01964, -0.08061 | -0.05012 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | 1.107, -1.195 | -0.04383 |
| native | hover.sweep | busy | visible_changes | count | -3, -2 | -2.5 |
| native | hover.sweep | busy | visible_gap | ms | -0.104, -0.1234 | -0.1137 |
| native | hover.sweep | small | capture_interval | ms | -0.07014, -0.01017 | -0.04015 |
| native | hover.sweep | small | gaps_over_budget | count | 0, 0 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | 1.1, 0.7555 | 0.9279 |
| native | hover.sweep | small | visible_changes | count | 0, 0 | 0 |
| native | hover.sweep | small | visible_gap | ms | -0.2716, 0.1076 | -0.08197 |
| native | hover.zoom | busy | first_change | ms | -0.7185, 3.48 | 1.381 |
| native | hover.zoom | small | first_change | ms | -0.6008, 9.878 | 4.639 |
