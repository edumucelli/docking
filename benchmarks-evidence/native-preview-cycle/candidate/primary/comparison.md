# Paired benchmark experiment

Host **primary**, topic **previews**. Baseline `73e7781c30ae734d9c1cd74ad2d4ceca16748ec2` and candidate `2aca00253bbdbe1c5be1fff79125bf83bf4d681e`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | window_preview.1_windows.first_hover | small | captured_thumbnail | ms | -5.946, 13.46, -5.286, 0.5266 | -2.38 |
| native | window_preview.1_windows.first_hover | small | first_visible_change | ms | -5.946, 13.46, -5.286, 0.5266 | -2.38 |
| native | window_preview.1_windows.repeat_hover | small | captured_thumbnail | ms | 4.289, -26.8, 5.315, -1.242 | 1.523 |
| native | window_preview.1_windows.repeat_hover | small | first_visible_change | ms | 4.289, -26.8, 5.315, -1.242 | 1.523 |
| native | window_preview.4_windows.first_hover | busy | captured_thumbnail | ms | -19.39, 7.316, -6.645, 21.83 | 0.3351 |
| native | window_preview.4_windows.first_hover | busy | first_visible_change | ms | -19.39, 7.316, -6.645, 21.83 | 0.3351 |
| native | window_preview.4_windows.repeat_hover | busy | captured_thumbnail | ms | -11.12, 6.344, 11.27, -10.89 | -2.273 |
| native | window_preview.4_windows.repeat_hover | busy | first_visible_change | ms | -11.12, 6.344, 11.27, -10.89 | -2.273 |
