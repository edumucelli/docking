# Paired benchmark experiment

Host **secondary**, topic **catalog**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `fae32fb011fc46d77e3b000c9fbe6e3f39d536c1`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | applications.discover.256 |  | mean | ms | 43.35, -24.93, 4.615 | 4.615 |
| component | applications.discover.32 |  | mean | ms | -5.772, -4.221, -5.748 | -5.748 |
| component | window_model.open_focus_close_batch.24 |  | mean | ms | 0.06387, -0.03436, 0.04446 | 0.04446 |
| component | window_model.open_focus_close_batch.8 |  | mean | ms | 0.01383, -0.001244, 0.002478 | 0.002478 |
