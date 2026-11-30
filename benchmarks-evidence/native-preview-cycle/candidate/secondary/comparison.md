# Paired benchmark experiment

Host **secondary**, topic **previews**. Baseline `73e7781c30ae734d9c1cd74ad2d4ceca16748ec2` and candidate `2aca00253bbdbe1c5be1fff79125bf83bf4d681e`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | window_preview.1_windows.first_hover | small | captured_thumbnail | ms | -10.89, 2.223, 28.76, 25.81 | 14.01 |
| native | window_preview.1_windows.first_hover | small | first_visible_change | ms | -10.89, 2.223, 28.76, 25.81 | 14.01 |
| native | window_preview.1_windows.repeat_hover | small | captured_thumbnail | ms | 1.639, 37.29, -6.665, -12.45 | -2.513 |
| native | window_preview.1_windows.repeat_hover | small | first_visible_change | ms | 1.639, 37.29, -6.665, -12.45 | -2.513 |
| native | window_preview.4_windows.first_hover | busy | captured_thumbnail | ms | -3.204, 22.95, 1.185, 5.679 | 3.432 |
| native | window_preview.4_windows.first_hover | busy | first_visible_change | ms | -3.204, 22.95, 1.185, 5.679 | 3.432 |
| native | window_preview.4_windows.repeat_hover | busy | captured_thumbnail | ms | -16.84, -2.8, 12.69, 16.68 | 4.943 |
| native | window_preview.4_windows.repeat_hover | busy | first_visible_change | ms | -16.84, -2.8, 12.69, 16.68 | 4.943 |
