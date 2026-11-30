# Paired benchmark experiment

Host **primary**, topic **previews**. Baseline `73e7781c30ae734d9c1cd74ad2d4ceca16748ec2` and candidate `73e7781c30ae734d9c1cd74ad2d4ceca16748ec2`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | window_preview.1_windows.first_hover | small | captured_thumbnail | ms | -5.677, -3.6, -6.345, -6.193 | -5.935 |
| native | window_preview.1_windows.first_hover | small | first_visible_change | ms | -5.677, -3.6, -6.345, -6.193 | -5.935 |
| native | window_preview.1_windows.repeat_hover | small | captured_thumbnail | ms | 16.9, 0.7211, -22.39, 23.31 | 8.811 |
| native | window_preview.1_windows.repeat_hover | small | first_visible_change | ms | 16.9, 0.7211, -22.39, 23.31 | 8.811 |
| native | window_preview.4_windows.first_hover | busy | captured_thumbnail | ms | 5.544, 7.381, -9.185, -14.6 | -1.82 |
| native | window_preview.4_windows.first_hover | busy | first_visible_change | ms | 5.544, 7.381, -9.185, -14.6 | -1.82 |
| native | window_preview.4_windows.repeat_hover | busy | captured_thumbnail | ms | -15.65, -3.44, -5.109, 8.308 | -4.275 |
| native | window_preview.4_windows.repeat_hover | busy | first_visible_change | ms | -15.65, -3.44, -5.109, 8.308 | -4.275 |
