# Paired benchmark experiment

Host **third**, topic **folder-stacks**. Baseline `92df2017061245ee52c56105ba280ab9914b023a` and candidate `92df2017061245ee52c56105ba280ab9914b023a`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | folder_stack.first_open | busy | first_visible_change | ms | -10.44, -3.391, 25.38, -0.5224 | -1.957 |
| native | folder_stack.first_open | busy | visible_thumbnail | ms | 5.241, -9.772, 19.43, 10.37 | 7.806 |
| native | folder_stack.first_open | small | first_visible_change | ms | -6.864, -4.767, 18.07, -2.331 | -3.549 |
| native | folder_stack.first_open | small | visible_thumbnail | ms | 6.895, 2.926, 6.495, -7.568 | 4.711 |
| native | folder_stack.repeat_open | busy | first_visible_change | ms | 0.733, -6.222, 2.662, 4.331 | 1.697 |
| native | folder_stack.repeat_open | busy | visible_thumbnail | ms | 4.115, 0.0814, 1.814, -11.2 | 0.9477 |
| native | folder_stack.repeat_open | small | first_visible_change | ms | 8.366, 6.711, 3.062, -4.509 | 4.887 |
| native | folder_stack.repeat_open | small | visible_thumbnail | ms | 2.986, 7.499, 2.223, -2.034 | 2.605 |
