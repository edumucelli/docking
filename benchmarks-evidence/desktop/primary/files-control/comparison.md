# Paired benchmark experiment

Host **primary**, topic **files**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `013d1fc891a4bb91990a082c8df11b62caa80177`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | config.load.256 |  | mean | ms | 0.03789, -0.008191 | 0.01485 |
| component | config.load.32 |  | mean | ms | 0.01462, -0.002963 | 0.00583 |
| component | config.save.256 |  | mean | ms | -0.2456, -0.3505 | -0.298 |
| component | config.save.32 |  | mean | ms | 0.03441, 0.008609 | 0.02151 |
| component | folder.cached_listing.256 |  | mean | ms | 0.008057, 0.02274 | 0.0154 |
| component | folder.cached_listing.32 |  | mean | ms | -0.006055, 0.002591 | -0.001732 |
| component | folder.enumerate.256 |  | mean | ms | -0.1507, -0.08774 | -0.1192 |
| component | folder.enumerate.32 |  | mean | ms | 0.1255, 0.009556 | 0.06754 |
| component | recent_files.filter.256 |  | mean | ms | 0.06376, 0.04971 | 0.05674 |
| component | recent_files.filter.32 |  | mean | ms | 0.02451, -0.02153 | 0.001488 |
