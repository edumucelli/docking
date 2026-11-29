# Paired benchmark experiment

Host **secondary**, topic **popups**. Baseline `6544fed733eb6305e40eec101b0cb536d68f38e8` and candidate `c8b1a2756a9bf46033431577d00d7800f61b82fd`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | applet_stack.first_open | busy | gtk_selectable_entry_drawn | ms | -1.079, 4.813 | 1.867 |
| native | applet_stack.first_open | small | gtk_selectable_entry_drawn | ms | -13.92, -7.083 | -10.5 |
| native | applet_stack.prewarm | busy | gtk_layout | ms | -0.2165, -0.5001 | -0.3583 |
| native | applet_stack.prewarm | small | gtk_layout | ms | 0.0705, -0.005902 | 0.0323 |
| native | applet_stack.prewarmed_open | busy | gtk_selectable_entry_drawn | ms | 5.551, -2.552 | 1.499 |
| native | applet_stack.prewarmed_open | small | gtk_selectable_entry_drawn | ms | 0.6211, 3.562 | 2.091 |
| native | applet_stack.refresh | busy | gtk_reconcile | ms | 0.8135, -0.7486 | 0.03241 |
| native | applet_stack.refresh | small | gtk_reconcile | ms | 0.2265, -0.8762 | -0.3248 |
| native | applet_stack.repeat_open | busy | gtk_selectable_entry_drawn | ms | -2.66, -1.914 | -2.287 |
| native | applet_stack.repeat_open | small | gtk_selectable_entry_drawn | ms | 0.5321, -4.305 | -1.886 |
| native | applet_stack.scroll | busy | gtk_scrolled_draw | ms | 0.2523, 1.879 | 1.065 |
| native | folder_stack.first_open | busy | first_visible_change | ms | 11.3, -12.84 | -0.7719 |
| native | folder_stack.first_open | busy | visible_thumbnail | ms | 11.3, -12.84 | -0.7719 |
| native | folder_stack.first_open | small | first_visible_change | ms | -5.853, -0.7146 | -3.284 |
| native | folder_stack.first_open | small | visible_thumbnail | ms | -5.853, -0.7146 | -3.284 |
| native | folder_stack.repeat_open | busy | first_visible_change | ms | -1.492, -2.609 | -2.051 |
| native | folder_stack.repeat_open | busy | visible_thumbnail | ms | -1.492, -2.609 | -2.051 |
| native | folder_stack.repeat_open | small | first_visible_change | ms | -2.54, 7.075 | 2.268 |
| native | folder_stack.repeat_open | small | visible_thumbnail | ms | -2.54, 7.075 | 2.268 |
| native | menu.context | busy | first_visible_change | ms | 3.671, -4.194 | -0.261 |
| native | menu.context | small | first_visible_change | ms | 0.3165, -10.53 | -5.105 |
| native | tooltip.applet.open | busy | first_visible_change | ms | 9.585, 2.274 | 5.93 |
| native | tooltip.applet.open | small | first_visible_change | ms | -8.471, 0.5553 | -3.958 |
| native | tooltip.launcher.open | busy | first_visible_change | ms | 4.315, 2.789 | 3.552 |
| native | tooltip.launcher.open | small | first_visible_change | ms | -31.3, -6.528 | -18.91 |
| native | tooltip.reposition | busy | gtk_moved | ms | -0.04894, -0.03764 | -0.04329 |
| native | tooltip.reposition | small | gtk_moved | ms | -0.01592, 0.142 | 0.06304 |
| native | tooltip.rich_applet.burst | busy | gtk_dispatch | ms | -0.6934, -1.962 | -1.328 |
| native | tooltip.rich_applet.burst | busy | gtk_last_tooltip_drawn | ms | -0.4623, 0.1171 | -0.1726 |
| native | tooltip.rich_applet.burst | busy | tooltip_builds | count | -7, -7 | -7 |
| native | tooltip.rich_applet.burst | small | gtk_dispatch | ms | -0.2578, -0.4583 | -0.3581 |
| native | tooltip.rich_applet.burst | small | gtk_last_tooltip_drawn | ms | -2.196, -2.082 | -2.139 |
| native | tooltip.rich_applet.burst | small | tooltip_builds | count | -2, -2 | -2 |
| native | tooltip.rich_applet.open | busy | gtk_first_draw | ms | -2.795, -0.915 | -1.855 |
| native | tooltip.rich_applet.open | small | gtk_first_draw | ms | 1.022, -3.952 | -1.465 |
| native | tooltip.sweep.initial | busy | first_visible_change | ms | 10.97, 10.33 | 10.65 |
| native | tooltip.sweep.initial | small | first_visible_change | ms | 4.13, -0.9493 | 1.59 |
| native | tooltip.sweep.reference | busy | first_visible_change | ms | 8.2, 0.1188 | 4.159 |
| native | tooltip.sweep.reference | small | first_visible_change | ms | -4.162, 1.991 | -1.085 |
| native | tooltip.sweep.replacement | busy | expected_content | ms | -24.19, 29.63 | 2.721 |
| native | tooltip.sweep.replacement | busy | first_visible_change | ms | -0.0965, 29.63 | 14.77 |
| native | tooltip.sweep.replacement | small | expected_content | ms | 0.003205, 1.54 | 0.7714 |
| native | tooltip.sweep.replacement | small | first_visible_change | ms | 11.39, 0.3332 | 5.862 |
| native | window.launch | busy | window_state | ms | -39.84, 25.94 | -6.955 |
| native | window.launch | small | window_state | ms | -39.59, -49.51 | -44.55 |
| native | window.minimize | busy | window_state | ms | -0.363, -4.929 | -2.646 |
| native | window.minimize | small | window_state | ms | 0.3615, 0.05385 | 0.2077 |
| native | window.restore | busy | window_state | ms | -6.385, -5.995 | -6.19 |
| native | window.restore | small | window_state | ms | -0.6588, -9.966 | -5.312 |
| native | window_preview.1_windows | small | captured_thumbnail | ms | -11.54, -13.05 | -12.3 |
| native | window_preview.1_windows | small | first_visible_change | ms | -11.54, -13.05 | -12.3 |
| native | window_preview.2_windows | busy | captured_thumbnail | ms | -20.86, 16.93 | -1.967 |
| native | window_preview.2_windows | busy | first_visible_change | ms | -20.86, 16.93 | -1.967 |
| native | window_preview.build | busy | gtk_cards | ms | -8.976, 6.066 | -1.455 |
| native | window_preview.build | small | gtk_cards | ms | -21.3, -0.6521 | -10.98 |
| native | window_preview.fallback | busy | gtk_cards | ms | -0.6298, 1.025 | 0.1977 |
| native | window_preview.fallback | small | gtk_cards | ms | -4.274, -1.84 | -3.057 |
| native | window_preview.reopen | busy | gtk_cards | ms | -9.315, 1.254 | -4.031 |
| native | window_preview.reopen | small | gtk_cards | ms | -11.01, 1.221 | -4.897 |
| native | window_preview.update | busy | gtk_cards | ms | -3.091, -0.1479 | -1.62 |
| native | window_preview.update | small | gtk_cards | ms | -4.732, 1 | -1.866 |
