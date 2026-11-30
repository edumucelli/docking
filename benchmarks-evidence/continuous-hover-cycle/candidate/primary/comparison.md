# Paired benchmark experiment

Host **primary**, topic **hover**. Baseline `4b48b202547b7086dd6c3306a9ef386a0d37fdc2` and candidate `d754725bcc2da3868eef358aa73178a10d3b1c7d`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | autohide.reveal | busy | first_dock_pixels | ms | -7.708, 11.96, 2.279, 0.7217 | 1.5 |
| native | autohide.reveal | small | first_dock_pixels | ms | -14.7, 7.566, -4.31, -17.09 | -9.504 |
| native | hover.continuous | busy | capture_interval | ms | 0.1562, 0.4724, 0.5201, -0.1522 | 0.3143 |
| native | hover.continuous | busy | first_tracked_motion | ms | -19.59, -21.1, -21.65, -15.44 | -20.35 |
| native | hover.continuous | busy | input_interval | ms | 0.000211, -0.001122, -0.002765, 0.000874 | -0.0004555 |
| native | hover.continuous | busy | longest_gap_while_moving | ms | -21.11, -14.89, -11.72, -20.66 | -17.77 |
| native | hover.continuous | busy | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | busy | settle_after_input | ms | -3.822, -14.27, -12.42, 1.871 | -8.119 |
| native | hover.continuous | small | capture_interval | ms | 0.1223, 0.2811, -0.1493, 0.07617 | 0.09922 |
| native | hover.continuous | small | first_tracked_motion | ms | -14.84, -11.44, -12.77, -14.64 | -13.71 |
| native | hover.continuous | small | input_interval | ms | -0.002239, -0.000895, 0.001511, -0.001219 | -0.001057 |
| native | hover.continuous | small | longest_gap_while_moving | ms | -24.71, -30.53, -24.48, -17.74 | -24.6 |
| native | hover.continuous | small | missed_icon_detections | count | 0, 0, 0, 0 | 0 |
| native | hover.continuous | small | settle_after_input | ms | -10.96, 14.94, -8.677, -23.35 | -9.816 |
| native | hover.sweep | busy | capture_interval | ms | 0.1594, 0.9574, 0.8686, -1.171 | 0.514 |
| native | hover.sweep | busy | gaps_over_budget | count | 0, 0, 0, 0 | 0 |
| native | hover.sweep | busy | longest_visible_gap | ms | -0.355, 1.058, -0.8422, -6.483 | -0.5986 |
| native | hover.sweep | busy | visible_changes | count | 1, 0, 0, 0 | 0 |
| native | hover.sweep | busy | visible_gap | ms | 0.2677, 1.323, 0.8335, -1.347 | 0.5506 |
| native | hover.sweep | small | capture_interval | ms | 0.02999, 0.3832, 0.1756, -0.6725 | 0.1028 |
| native | hover.sweep | small | gaps_over_budget | count | 0, 0, 0, 1 | 0 |
| native | hover.sweep | small | longest_visible_gap | ms | 5.821, 2.109, 1.193, 5.089 | 3.599 |
| native | hover.sweep | small | visible_changes | count | 1, 0, -1, 0 | 0 |
| native | hover.sweep | small | visible_gap | ms | 0.1398, 0.1344, 0.4345, 1.669 | 0.2871 |
| native | hover.zoom | busy | first_change | ms | -15.56, -11.29, -13.71, -13.47 | -13.59 |
| native | hover.zoom | small | first_change | ms | -12.32, -13.91, -12.25, -13.71 | -13.02 |
