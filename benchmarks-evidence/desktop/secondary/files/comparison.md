# Paired benchmark experiment

Host **secondary**, topic **files**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `dcf50e3fe773d8ec5b183654d509521256ea667f`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | config.load.256 |  | mean | ms | -0.002122, 0.1627, -0.1293 | -0.002122 |
| component | config.load.32 |  | mean | ms | -0.01182, -0.0695, -0.08345 | -0.0695 |
| component | config.save.256 |  | mean | ms | 1.233, 1.242, -0.1014 | 1.233 |
| component | config.save.32 |  | mean | ms | -0.0134, -0.1513, -0.2872 | -0.1513 |
| component | folder.cached_listing.256 |  | mean | ms | -0.09921, -0.09304, -0.1818 | -0.09921 |
| component | folder.cached_listing.32 |  | mean | ms | -0.01532, -0.02973, -0.01452 | -0.01532 |
| component | folder.enumerate.256 |  | mean | ms | 0.1249, 0.09737, -2.418 | 0.09737 |
| component | folder.enumerate.32 |  | mean | ms | -0.03452, 0.1563, -0.01298 | -0.01298 |
| component | recent_files.filter.256 |  | mean | ms | 0.04475, 0.03786, 0.1268 | 0.04475 |
| component | recent_files.filter.32 |  | mean | ms | -0.003517, -0.09773, -0.04732 | -0.04732 |
