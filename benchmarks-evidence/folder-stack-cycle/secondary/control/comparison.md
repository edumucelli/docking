# Paired benchmark experiment

Host **secondary**, topic **folder-stacks**. Baseline `92df2017061245ee52c56105ba280ab9914b023a` and candidate `92df2017061245ee52c56105ba280ab9914b023a`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | folder_stack.first_open | busy | first_visible_change | ms | -7.384, 2.637, -4.839, 4.233 | -1.101 |
| native | folder_stack.first_open | busy | visible_thumbnail | ms | -6.563, 15.3, -22.58, 3.27 | -1.646 |
| native | folder_stack.first_open | small | first_visible_change | ms | 5.44, 2.11, -6.974, -7.306 | -2.432 |
| native | folder_stack.first_open | small | visible_thumbnail | ms | -3.549, 12.39, 3.878, 7.546 | 5.712 |
| native | folder_stack.repeat_open | busy | first_visible_change | ms | -2.716, 1.608, 1.513, 15.43 | 1.561 |
| native | folder_stack.repeat_open | busy | visible_thumbnail | ms | 11.25, -6.457, 9.719, 1.704 | 5.712 |
| native | folder_stack.repeat_open | small | first_visible_change | ms | 6.788, -25.04, -0.8233, -2.238 | -1.531 |
| native | folder_stack.repeat_open | small | visible_thumbnail | ms | -4.337, -13.97, 21.46, -3.321 | -3.829 |
