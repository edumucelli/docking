# Paired benchmark experiment

Host **primary**, topic **files**. Baseline `6544fed733eb6305e40eec101b0cb536d68f38e8` and candidate `ca2aa49827db42b4131cc02b023571ddfda41e8d`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | config.load.256 |  | mean | ms | 0.05121, -0.0182 | 0.01651 |
| component | config.load.32 |  | mean | ms | 0.00527, -0.007863 | -0.001297 |
| component | config.save.256 |  | mean | ms | -0.003914, -0.161 | -0.08245 |
| component | config.save.32 |  | mean | ms | -0.01035, 0.009283 | -0.0005326 |
| component | folder.cached_listing.256 |  | mean | ms | -0.08904, -0.08849 | -0.08876 |
| component | folder.cached_listing.32 |  | mean | ms | -0.0117, -0.01883 | -0.01527 |
| component | folder.enumerate.256 |  | mean | ms | -0.2959, 0.2678 | -0.01406 |
| component | folder.enumerate.32 |  | mean | ms | -0.03043, 0.033 | 0.001288 |
| component | recent_files.filter.256 |  | mean | ms | -0.1245, 0.1211 | -0.001712 |
| component | recent_files.filter.32 |  | mean | ms | -0.005507, -0.0007748 | -0.003141 |
