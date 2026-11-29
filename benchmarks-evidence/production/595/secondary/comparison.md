# Paired benchmark experiment

Host **secondary**, topic **files**. Baseline `6544fed733eb6305e40eec101b0cb536d68f38e8` and candidate `c2898835400c872022e105498a5ef9fc46e55f40`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | config.load.256 |  | mean | ms | -0.03338, -0.07175 | -0.05257 |
| component | config.load.32 |  | mean | ms | -0.0164, -0.007321 | -0.01186 |
| component | config.save.256 |  | mean | ms | 0.03018, -0.3148 | -0.1423 |
| component | config.save.32 |  | mean | ms | -0.1921, 0.03091 | -0.08057 |
| component | folder.cached_listing.256 |  | mean | ms | -0.1749, -0.1459 | -0.1604 |
| component | folder.cached_listing.32 |  | mean | ms | -0.03267, -0.01828 | -0.02548 |
| component | folder.enumerate.256 |  | mean | ms | -1.988, -0.743 | -1.366 |
| component | folder.enumerate.32 |  | mean | ms | -0.365, -0.249 | -0.307 |
| component | recent_files.filter.256 |  | mean | ms | -0.4017, -0.3227 | -0.3622 |
| component | recent_files.filter.32 |  | mean | ms | -0.01809, 0.01607 | -0.001013 |
