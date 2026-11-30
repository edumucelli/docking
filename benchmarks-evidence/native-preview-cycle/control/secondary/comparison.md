# Paired benchmark experiment

Host **secondary**, topic **previews**. Baseline `73e7781c30ae734d9c1cd74ad2d4ceca16748ec2` and candidate `73e7781c30ae734d9c1cd74ad2d4ceca16748ec2`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | window_preview.1_windows.first_hover | small | captured_thumbnail | ms | 14.13, -14.7, -5.153, -13.11 | -9.131 |
| native | window_preview.1_windows.first_hover | small | first_visible_change | ms | 14.13, -14.7, -5.153, -13.11 | -9.131 |
| native | window_preview.1_windows.repeat_hover | small | captured_thumbnail | ms | 20.92, -9.415, 26.4, 11.31 | 16.11 |
| native | window_preview.1_windows.repeat_hover | small | first_visible_change | ms | 20.92, -9.415, 26.4, 11.31 | 16.11 |
| native | window_preview.4_windows.first_hover | busy | captured_thumbnail | ms | -31.67, 7.657, 14.63, -14.54 | -3.443 |
| native | window_preview.4_windows.first_hover | busy | first_visible_change | ms | -31.67, 7.657, 14.63, -14.54 | -3.443 |
| native | window_preview.4_windows.repeat_hover | busy | captured_thumbnail | ms | -21.07, -1.517, 2.151, -12.81 | -7.163 |
| native | window_preview.4_windows.repeat_hover | busy | first_visible_change | ms | -21.07, -1.517, 2.151, -12.81 | -7.163 |
