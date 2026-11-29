# Paired benchmark experiment

Host **secondary**, topic **applets**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `013d1fc891a4bb91990a082c8df11b62caa80177`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | applet.system_monitor.update |  | mean | ms | -0.1616, 0.04994 | -0.05585 |
| component | tray.status_notifier.icon_burst |  | mean | ms | -0.05501, 0.4151 | 0.1801 |
| native | tray.x11_legacy_owner | busy | mean_lookup | ms | 0.07072, 0.4093 | 0.24 |
| native | tray.x11_legacy_owner | small | mean_lookup | ms | 0.8436, 0.2086 | 0.5261 |
