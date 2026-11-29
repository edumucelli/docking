# Paired benchmark experiment

Host **primary**, topic **files**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `dcf50e3fe773d8ec5b183654d509521256ea667f`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | config.load.256 |  | mean | ms | 0.07985, -0.0008525, -0.01073 | -0.0008525 |
| component | config.load.32 |  | mean | ms | -0.002367, 0.008544, 0.0113 | 0.008544 |
| component | config.save.256 |  | mean | ms | -0.1917, 0.1295, -0.1507 | -0.1507 |
| component | config.save.32 |  | mean | ms | -0.0001784, 0.009935, -0.006091 | -0.0001784 |
| component | folder.cached_listing.256 |  | mean | ms | -0.09273, -0.09416, -0.08401 | -0.09273 |
| component | folder.cached_listing.32 |  | mean | ms | -0.0192, -0.01675, -0.01836 | -0.01836 |
| component | folder.enumerate.256 |  | mean | ms | -0.061, 0.1546, 0.7063 | 0.1546 |
| component | folder.enumerate.32 |  | mean | ms | 0.05532, -0.09208, 0.03282 | 0.03282 |
| component | recent_files.filter.256 |  | mean | ms | 0.309, -0.1528, 0.1968 | 0.1968 |
| component | recent_files.filter.32 |  | mean | ms | 0.0004324, -0.0008165, -0.005791 | -0.0008165 |
