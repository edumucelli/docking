# Third-host headless Wayland baseline

Two private headless Pixman sessions on Ubuntu 26.04 LTS used Sway 1.11.
Each ran six fresh Docking processes with five-second idle windows. The
harness was pinned to `58b40c04` and Docking to `6544fed7`, as in the
previous Wayland pilot. Grim captured pixels and the virtual pointer
generated motion. XWayland was disabled.

| Workload | First run median | Repeat median |
| --- | ---: | ---: |
| First dock pixels | 702.95 ms | 698.21 ms |
| D-Bus readiness | 680.04 ms | 679.03 ms |
| First observed hover change | 50.41 ms | 51.57 ms |
| Visible idle CPU | 0.00 ms/s | 1.00 ms/s |
| Visible idle RSS | 83.67 MiB | 83.52 MiB |

These are native Wayland measurements from the new machine. The paired
Search comparisons used private X11 sessions and have their own report.

[Wayland baseline observations](baseline/native.json) · [Repeat observations](repeat/native.json)
