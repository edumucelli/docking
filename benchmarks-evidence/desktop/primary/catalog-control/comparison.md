# Paired benchmark experiment

Host **primary**, topic **catalog**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `013d1fc891a4bb91990a082c8df11b62caa80177`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | applications.discover.256 |  | mean | ms | 51.05, -20.78 | 15.13 |
| component | applications.discover.32 |  | mean | ms | -5.53, -2.874 | -4.202 |
| component | window_model.open_focus_close_batch.24 |  | mean | ms | -0.003551, -0.02847 | -0.01601 |
| component | window_model.open_focus_close_batch.8 |  | mean | ms | 0.002879, -0.003315 | -0.0002178 |
