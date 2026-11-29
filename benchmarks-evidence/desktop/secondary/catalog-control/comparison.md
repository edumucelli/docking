# Paired benchmark experiment

Host **secondary**, topic **catalog**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `013d1fc891a4bb91990a082c8df11b62caa80177`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | applications.discover.256 |  | mean | ms | 26.45, 20.73 | 23.59 |
| component | applications.discover.32 |  | mean | ms | 0.2768, -10.53 | -5.127 |
| component | window_model.open_focus_close_batch.24 |  | mean | ms | 0.01701, 0.08604 | 0.05152 |
| component | window_model.open_focus_close_batch.8 |  | mean | ms | 0.01702, -0.03557 | -0.009276 |
