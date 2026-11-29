# Paired benchmark experiment

Host **secondary**, topic **applets**. Baseline `6544fed733eb6305e40eec101b0cb536d68f38e8` and candidate `0c5a43e70751a07df0eab384c5919d08c55ab91d`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | tray.x11_legacy_owner | busy | mean_lookup | ms | -5.176, -5.331 | -5.253 |
| native | tray.x11_legacy_owner | small | mean_lookup | ms | -5.656, -5.69 | -5.673 |
