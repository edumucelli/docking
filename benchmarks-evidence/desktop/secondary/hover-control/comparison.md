# Paired benchmark experiment

Host **secondary**, topic **hover**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `013d1fc891a4bb91990a082c8df11b62caa80177`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | cairo.rebuild_hover_sweep.20items.2x |  | mean | ms | -8.081, 2.788 | -2.646 |
| component | cairo.rebuild_hover_sweep.6items.1x |  | mean | ms | -1.582, 0.6468 | -0.4676 |
| component | cairo.warm_hover_sweep.20items.2x |  | mean | ms | -6.288, 2.055 | -2.116 |
| component | cairo.warm_hover_sweep.6items.1x |  | mean | ms | 0.09772, 1.384 | 0.7407 |
| component | geometry.hover_sweep.20items.2x |  | mean | ms | -0.7238, 1.096 | 0.1859 |
| component | geometry.hover_sweep.6items.1x |  | mean | ms | 0.08963, 0.5919 | 0.3408 |
| native | autohide.reveal | busy | first_dock_pixels | ms | -5.531, -3.12 | -4.325 |
| native | autohide.reveal | small | first_dock_pixels | ms | -7.888, 6.489 | -0.6996 |
| native | hover.continuous | busy | capture_interval | ms | 0.3223, -0.1878 | 0.06725 |
| native | hover.continuous | busy | first_tracked_motion | ms | -4.05, -1.374 | -2.712 |
| native | hover.continuous | busy | input_interval | ms | 0.002009, 0.002754 | 0.002381 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | 12.07, -14.71 | -1.319 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | -0.601, -0.9392 | -0.7701 |
| native | hover.continuous | small | capture_interval | ms | -0.1467, 0.1926 | 0.02294 |
| native | hover.continuous | small | first_tracked_motion | ms | -4.914, -2.79 | -3.852 |
| native | hover.continuous | small | input_interval | ms | 0.002721, 0.001229 | 0.001975 |
| native | hover.continuous | small | longest_gap_while_moving | ms | 14.73, -15.79 | -0.5316 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | -7.803, -10.81 | -9.309 |
| native | hover.sweep | busy | capture_interval | ms | 1.458, 0.4289 | 0.9434 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | -0.4546, -1.72 | -1.087 |
| native | hover.sweep | busy | visible_changes | count | 0, -4 | -2 |
| native | hover.sweep | busy | visible_gap | ms | 1.751, 0.9055 | 1.328 |
| native | hover.sweep | small | capture_interval | ms | -0.4039, 1.08 | 0.338 |
| native | hover.sweep | small | gaps_over_budget | count | 1, 0 | 0.5 |
| native | hover.sweep | small | longest_visible_gap | ms | 4.27, 7.684 | 5.977 |
| native | hover.sweep | small | visible_changes | count | 2, -2 | 0 |
| native | hover.sweep | small | visible_gap | ms | -0.8222, 0.3731 | -0.2246 |
| native | hover.zoom | busy | first_change | ms | -3.907, -8.364 | -6.136 |
| native | hover.zoom | small | first_change | ms | 3.351, 4.782 | 4.066 |
