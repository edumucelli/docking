# Paired benchmark experiment

Host **secondary**, topic **applets**. Baseline `53b30023d4caafd5a98465b730570078b12f9ddf` and candidate `8604b80ed7f97bfdf48ea40a49a694737ce076f9`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | tray.x11_legacy_owner | busy | mean_lookup | ms | -5.404, -5.415 | -5.41 |
| native | tray.x11_legacy_owner | small | mean_lookup | ms | -5.165, -5.443 | -5.304 |
