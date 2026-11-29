# Paired benchmark experiment

Host **secondary**, topic **files**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `013d1fc891a4bb91990a082c8df11b62caa80177`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | config.load.256 |  | mean | ms | -0.2111, -0.1995 | -0.2053 |
| component | config.load.32 |  | mean | ms | 0.002691, -0.006828 | -0.002069 |
| component | config.save.256 |  | mean | ms | -0.239, 0.0358 | -0.1016 |
| component | config.save.32 |  | mean | ms | 0.04392, 0.03799 | 0.04095 |
| component | folder.cached_listing.256 |  | mean | ms | 0.04067, -0.005536 | 0.01757 |
| component | folder.cached_listing.32 |  | mean | ms | -0.02971, 0.0003981 | -0.01466 |
| component | folder.enumerate.256 |  | mean | ms | 1.411, 0.06904 | 0.7401 |
| component | folder.enumerate.32 |  | mean | ms | 0.1444, 0.1515 | 0.1479 |
| component | recent_files.filter.256 |  | mean | ms | 0.09766, 0.02516 | 0.06141 |
| component | recent_files.filter.32 |  | mean | ms | -0.1015, -0.00284 | -0.05218 |
