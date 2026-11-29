# Headless Sway baseline

Two private Sway 1.11 sessions ran six fresh Docking processes each on the
secondary host. The production target was `6544fed7` and the measurement
harness was `58b40c04`. Sway used its headless Pixman output with XWayland
disabled. Grim supplied output pixels and the visual harness supplied the
virtual pointer. The initial fixture has three launcher items.

| Workload | First run median | Repeat median |
| --- | ---: | ---: |
| First dock pixels | 652 ms | 661 ms |
| D-Bus readiness | 635 ms | 658 ms |
| First observed hover change | 45 ms | 59 ms |
| Visible idle CPU over 5 seconds | 2.0 ms/s | 2.0 ms/s |
| Visible idle RSS | 84.2 MiB | 84.0 MiB |

This calibrates the Sway workloads on one machine. Their capture and
input path differ from the X11 workloads.

[Raw baseline](secondary/baseline/native.json) ·
[Raw repeat](secondary/repeat/native.json) ·
[Comparison](secondary/comparison.md)
