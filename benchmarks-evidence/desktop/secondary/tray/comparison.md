# Paired benchmark experiment

Host **secondary**, topic **applets**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `d943ada6cf77477a1282714b4e860d84c4a63ef6`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | applet.system_monitor.update |  | mean | ms | -0.02326, 0.01311, -0.008436 | -0.008436 |
| component | tray.status_notifier.icon_burst |  | mean | ms | -0.1056, -0.1249, 0.04637 | -0.1056 |
| native | tray.x11_legacy_owner | busy | mean_lookup | ms | -5.739, -5.413, -5.14 | -5.413 |
| native | tray.x11_legacy_owner | small | mean_lookup | ms | -5.375, -4.807, -4.959 | -4.959 |
