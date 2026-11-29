# Docking benchmark comparison

Host **secondary**. Baseline `6544fed733eb6305e40eec101b0cb536d68f38e8`, candidate `6544fed733eb6305e40eec101b0cb536d68f38e8`.

## Native observations

| Workload | Profile | Metric | Unit | Baseline median | Candidate median | Change | Baseline incomplete | Candidate incomplete | Baseline p95 | Candidate p95 | Absolute change | Baseline repeat shift | Assessment |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| hover.zoom | small | first_change | ms | 44.76 | 59.04 | +31.9% | 0/6 | 0/6 | 49.34 | 121.2 | 14.27 | — | — |
| idle.visible | small | dock_cpu_per_second | ms/s | 2 | 2 | +0.0% | 0/6 | 0/6 | 2 | 5 | 3.672e-05 | — | — |
| idle.visible | small | resident_memory | MiB | 84.21 | 84.04 | -0.2% | 0/6 | 0/6 | 85.17 | 84.2 | -0.1758 | — | — |
| lifecycle.startup | small | first_dock_pixels | ms | 652.3 | 661.4 | +1.4% | 0/6 | 0/6 | 975.8 | 682.9 | 9.155 | — | — |
| lifecycle.startup | small | functional_readiness | ms | 634.5 | 657.5 | +3.6% | 0/6 | 0/6 | 970.1 | 678.8 | 23.01 | — | — |
