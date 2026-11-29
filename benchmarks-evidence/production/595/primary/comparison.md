# Paired benchmark experiment

Host **primary**, topic **files**. Baseline `6544fed733eb6305e40eec101b0cb536d68f38e8` and candidate `c2898835400c872022e105498a5ef9fc46e55f40`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | config.load.256 |  | mean | ms | -0.01217, -0.009834 | -0.011 |
| component | config.load.32 |  | mean | ms | 0.01834, 0.005671 | 0.01201 |
| component | config.save.256 |  | mean | ms | 0.001499, 0.03042 | 0.01596 |
| component | config.save.32 |  | mean | ms | 0.0294, 0.009785 | 0.01959 |
| component | folder.cached_listing.256 |  | mean | ms | -0.08615, -0.08806 | -0.08711 |
| component | folder.cached_listing.32 |  | mean | ms | -0.01739, -0.01089 | -0.01414 |
| component | folder.enumerate.256 |  | mean | ms | 0.7516, -0.177 | 0.2873 |
| component | folder.enumerate.32 |  | mean | ms | -0.02005, 0.01083 | -0.00461 |
| component | recent_files.filter.256 |  | mean | ms | -0.03469, 0.08405 | 0.02468 |
| component | recent_files.filter.32 |  | mean | ms | -0.03184, 0.004441 | -0.0137 |
