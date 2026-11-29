# Paired benchmark experiment

Host **primary**, topic **applets**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `d943ada6cf77477a1282714b4e860d84c4a63ef6`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | applet.system_monitor.update |  | mean | ms | 0.004252, -0.0132, 0.006886 | 0.004252 |
| component | tray.status_notifier.icon_burst |  | mean | ms | 0.1031, -0.04888, -0.0022 | -0.0022 |
| native | tray.x11_legacy_owner | busy | mean_lookup | ms | -4.232, -4.524, -3.994 | -4.232 |
| native | tray.x11_legacy_owner | small | mean_lookup | ms | -4.385, -4.251, -4.285 | -4.285 |
