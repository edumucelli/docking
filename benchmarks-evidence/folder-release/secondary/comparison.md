# Paired benchmark experiment

Host **secondary**, topic **files**. Baseline `6544fed733eb6305e40eec101b0cb536d68f38e8` and candidate `ca2aa49827db42b4131cc02b023571ddfda41e8d`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | config.load.256 |  | mean | ms | -0.02878, 0.2499 | 0.1106 |
| component | config.load.32 |  | mean | ms | -0.07152, -0.09649 | -0.08401 |
| component | config.save.256 |  | mean | ms | 0.07821, 0.406 | 0.2421 |
| component | config.save.32 |  | mean | ms | -0.1839, -0.1168 | -0.1504 |
| component | folder.cached_listing.256 |  | mean | ms | -0.1257, -0.1277 | -0.1267 |
| component | folder.cached_listing.32 |  | mean | ms | -0.01163, -0.02706 | -0.01934 |
| component | folder.enumerate.256 |  | mean | ms | -1.521, 1.616 | 0.04753 |
| component | folder.enumerate.32 |  | mean | ms | -0.1412, -0.008089 | -0.07463 |
| component | recent_files.filter.256 |  | mean | ms | -0.2761, 0.4202 | 0.07204 |
| component | recent_files.filter.32 |  | mean | ms | -0.01864, -0.04285 | -0.03074 |
