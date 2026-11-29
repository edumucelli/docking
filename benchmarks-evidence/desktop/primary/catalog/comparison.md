# Paired benchmark experiment

Host **primary**, topic **catalog**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `fae32fb011fc46d77e3b000c9fbe6e3f39d536c1`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | applications.discover.256 |  | mean | ms | -10.47, -15.11, -17.83 | -15.11 |
| component | applications.discover.32 |  | mean | ms | -3.741, -1.215, -2.882 | -2.882 |
| component | window_model.open_focus_close_batch.24 |  | mean | ms | 0.04101, -0.001878, -0.002147 | -0.001878 |
| component | window_model.open_focus_close_batch.8 |  | mean | ms | -0.0008862, 0.006852, -0.0002537 | -0.0002537 |
