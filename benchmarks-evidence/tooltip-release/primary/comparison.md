# Paired benchmark experiment

Host **primary**, topic **popups**. Baseline `6544fed733eb6305e40eec101b0cb536d68f38e8` and candidate `c8b1a2756a9bf46033431577d00d7800f61b82fd`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | applet_stack.first_open | busy | gtk_selectable_entry_drawn | ms | 2.545, -0.5173 | 1.014 |
| native | applet_stack.first_open | small | gtk_selectable_entry_drawn | ms | 2.159, -0.6736 | 0.7427 |
| native | applet_stack.prewarm | busy | gtk_layout | ms | -0.01578, -0.004711 | -0.01025 |
| native | applet_stack.prewarm | small | gtk_layout | ms | -0.006848, -0.001151 | -0.004 |
| native | applet_stack.prewarmed_open | busy | gtk_selectable_entry_drawn | ms | -0.7678, -0.3883 | -0.5781 |
| native | applet_stack.prewarmed_open | small | gtk_selectable_entry_drawn | ms | 0.1903, 0.67 | 0.4301 |
| native | applet_stack.refresh | busy | gtk_reconcile | ms | -0.03864, 0.3027 | 0.132 |
| native | applet_stack.refresh | small | gtk_reconcile | ms | -0.2439, 0.3148 | 0.03546 |
| native | applet_stack.repeat_open | busy | gtk_selectable_entry_drawn | ms | -0.911, -1.095 | -1.003 |
| native | applet_stack.repeat_open | small | gtk_selectable_entry_drawn | ms | -1.925, -0.606 | -1.266 |
| native | applet_stack.scroll | busy | gtk_scrolled_draw | ms | -0.08693, -0.2212 | -0.1541 |
| native | folder_stack.first_open | busy | first_visible_change | ms | -3.601, -0.1132 | -1.857 |
| native | folder_stack.first_open | busy | visible_thumbnail | ms | -3.601, -0.1132 | -1.857 |
| native | folder_stack.first_open | small | first_visible_change | ms | 35.37, 4.288 | 19.83 |
| native | folder_stack.first_open | small | visible_thumbnail | ms | 35.37, 4.288 | 19.83 |
| native | folder_stack.repeat_open | busy | first_visible_change | ms | -4.82, -0.9044 | -2.862 |
| native | folder_stack.repeat_open | busy | visible_thumbnail | ms | -4.82, -0.9044 | -2.862 |
| native | folder_stack.repeat_open | small | first_visible_change | ms | -3.204, 2.934 | -0.1349 |
| native | folder_stack.repeat_open | small | visible_thumbnail | ms | -3.204, 2.934 | -0.1349 |
| native | menu.context | busy | first_visible_change | ms | 10.11, 0.3471 | 5.23 |
| native | menu.context | small | first_visible_change | ms | 1.482, -1.836 | -0.177 |
| native | tooltip.applet.open | busy | first_visible_change | ms | 3.117, 0.7437 | 1.93 |
| native | tooltip.applet.open | small | first_visible_change | ms | 5.262, 1.724 | 3.493 |
| native | tooltip.launcher.open | busy | first_visible_change | ms | 2.898, 2.274 | 2.586 |
| native | tooltip.launcher.open | small | first_visible_change | ms | 0.1312, -1.062 | -0.4656 |
| native | tooltip.reposition | busy | gtk_moved | ms | 0.01951, 0.07976 | 0.04963 |
| native | tooltip.reposition | small | gtk_moved | ms | 0.02298, -0.03576 | -0.006393 |
| native | tooltip.rich_applet.burst | busy | gtk_dispatch | ms | -0.8801, -0.7161 | -0.7981 |
| native | tooltip.rich_applet.burst | busy | gtk_last_tooltip_drawn | ms | -0.7239, 1.732 | 0.504 |
| native | tooltip.rich_applet.burst | busy | tooltip_builds | count | -7, -7 | -7 |
| native | tooltip.rich_applet.burst | small | gtk_dispatch | ms | -0.0772, -0.1276 | -0.1024 |
| native | tooltip.rich_applet.burst | small | gtk_last_tooltip_drawn | ms | 0.7323, 0.211 | 0.4717 |
| native | tooltip.rich_applet.burst | small | tooltip_builds | count | -2, -2 | -2 |
| native | tooltip.rich_applet.open | busy | gtk_first_draw | ms | -0.5478, 2.547 | 0.9998 |
| native | tooltip.rich_applet.open | small | gtk_first_draw | ms | 5.107, 6.046 | 5.577 |
| native | tooltip.sweep.initial | busy | first_visible_change | ms | 0.2165, -1.146 | -0.4645 |
| native | tooltip.sweep.initial | small | first_visible_change | ms | -0.003545, -3.85 | -1.927 |
| native | tooltip.sweep.reference | busy | first_visible_change | ms | 1.121, 0.4379 | 0.7793 |
| native | tooltip.sweep.reference | small | first_visible_change | ms | 9.499, 0.07758 | 4.788 |
| native | tooltip.sweep.replacement | busy | expected_content | ms | 2.232, 0.119 | 1.176 |
| native | tooltip.sweep.replacement | busy | first_visible_change | ms | -0.3608, 22.95 | 11.3 |
| native | tooltip.sweep.replacement | small | expected_content | ms | -2.597, -1.926 | -2.261 |
| native | tooltip.sweep.replacement | small | first_visible_change | ms | 0.6479, -1.54 | -0.4459 |
| native | window.launch | busy | window_state | ms | 0.5951, 9.204 | 4.899 |
| native | window.launch | small | window_state | ms | 12.96, -49.34 | -18.19 |
| native | window.minimize | busy | window_state | ms | 0.07053, -0.08253 | -0.006003 |
| native | window.minimize | small | window_state | ms | -0.01456, 0.505 | 0.2452 |
| native | window.restore | busy | window_state | ms | -1.137, -8.806 | -4.972 |
| native | window.restore | small | window_state | ms | 0.7832, 2.283 | 1.533 |
| native | window_preview.1_windows | small | captured_thumbnail | ms | 9.47, -11.74 | -1.135 |
| native | window_preview.1_windows | small | first_visible_change | ms | 9.47, -11.74 | -1.135 |
| native | window_preview.2_windows | busy | captured_thumbnail | ms | -0.4565, 25.21 | 12.38 |
| native | window_preview.2_windows | busy | first_visible_change | ms | -0.4565, 25.21 | 12.38 |
| native | window_preview.build | busy | gtk_cards | ms | -0.2843, -0.6686 | -0.4765 |
| native | window_preview.build | small | gtk_cards | ms | 0.4763, 0.8473 | 0.6618 |
| native | window_preview.fallback | busy | gtk_cards | ms | 0.4238, -0.1909 | 0.1164 |
| native | window_preview.fallback | small | gtk_cards | ms | -0.7367, 0.1446 | -0.2961 |
| native | window_preview.reopen | busy | gtk_cards | ms | -0.2481, 1 | 0.376 |
| native | window_preview.reopen | small | gtk_cards | ms | 0.8997, -0.4216 | 0.2391 |
| native | window_preview.update | busy | gtk_cards | ms | 0.1498, 1.077 | 0.6136 |
| native | window_preview.update | small | gtk_cards | ms | 0.5088, 0.4009 | 0.4549 |
