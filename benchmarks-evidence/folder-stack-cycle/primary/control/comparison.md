# Paired benchmark experiment

Host **primary**, topic **folder-stacks**. Baseline `92df2017061245ee52c56105ba280ab9914b023a` and candidate `92df2017061245ee52c56105ba280ab9914b023a`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | folder_stack.first_open | busy | first_visible_change | ms | 3.223, 6.118, 3.018, -5.085 | 3.121 |
| native | folder_stack.first_open | busy | visible_thumbnail | ms | 0.7842, 10.2, 7.925, -0.1201 | 4.354 |
| native | folder_stack.first_open | small | first_visible_change | ms | 16.6, 17.12, 6.659, -30.3 | 11.63 |
| native | folder_stack.first_open | small | visible_thumbnail | ms | -5.584, -7.482, -1.047, -16.6 | -6.533 |
| native | folder_stack.repeat_open | busy | first_visible_change | ms | -8.661, 4.175, -15.16, -2.602 | -5.632 |
| native | folder_stack.repeat_open | busy | visible_thumbnail | ms | -11.31, 5.124, -13.66, -5.673 | -8.489 |
| native | folder_stack.repeat_open | small | first_visible_change | ms | -7.613, 5.028, -3.708, 15.14 | 0.6598 |
| native | folder_stack.repeat_open | small | visible_thumbnail | ms | -5.421, 4.858, -9.865, -1.849 | -3.635 |
