# Paired benchmark experiment

Host **primary**, topic **applets**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `013d1fc891a4bb91990a082c8df11b62caa80177`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| component | applet.system_monitor.update |  | mean | ms | -0.04186, -0.007334 | -0.0246 |
| component | tray.status_notifier.icon_burst |  | mean | ms | -0.1328, -0.03002 | -0.08143 |
| native | tray.x11_legacy_owner | busy | mean_lookup | ms | 0.2128, -3.624 | -1.706 |
| native | tray.x11_legacy_owner | small | mean_lookup | ms | 0.1794, -1.081 | -0.4508 |
