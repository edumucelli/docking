# Paired benchmark experiment

Host **primary**, topic **popups**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `e40382a39eca59d8fab8e6da4994f8ecfa5df271`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | applet_stack.first_open | busy | gtk_selectable_entry_drawn | ms | -3.74, -4.549, 0.9885 | -3.74 |
| native | applet_stack.first_open | small | gtk_selectable_entry_drawn | ms | -1.681, -0.03453, -0.9535 | -0.9535 |
| native | applet_stack.prewarm | busy | gtk_layout | ms | -0.2174, -0.181, 0.4346 | -0.181 |
| native | applet_stack.prewarm | small | gtk_layout | ms | -0.03524, -0.0537, -0.06103 | -0.0537 |
| native | applet_stack.prewarmed_open | busy | gtk_selectable_entry_drawn | ms | -6.153, -1.067, 1.089 | -1.067 |
| native | applet_stack.prewarmed_open | small | gtk_selectable_entry_drawn | ms | 1.404, 0.6852, -0.8358 | 0.6852 |
| native | applet_stack.refresh | busy | gtk_reconcile | ms | -2.825, -0.5409, 0.7838 | -0.5409 |
| native | applet_stack.refresh | small | gtk_reconcile | ms | 0.2414, 1.772, 0.6316 | 0.6316 |
| native | applet_stack.repeat_open | busy | gtk_selectable_entry_drawn | ms | -13.09, 4.697, -0.1919 | -0.1919 |
| native | applet_stack.repeat_open | small | gtk_selectable_entry_drawn | ms | 1.446, -1.075, 0.5578 | 0.5578 |
| native | applet_stack.scroll | busy | gtk_scrolled_draw | ms | -4.479, -8.146, 6.083 | -4.479 |
| native | folder_stack.first_open | busy | first_visible_change | ms | -15.58, 8.535, 4.431 | 4.431 |
| native | folder_stack.first_open | busy | visible_thumbnail | ms | -15.58, 8.535, 4.431 | 4.431 |
| native | folder_stack.first_open | small | first_visible_change | ms | 13.76, -22.87, 4.465 | 4.465 |
| native | folder_stack.first_open | small | visible_thumbnail | ms | 13.76, -22.87, 4.465 | 4.465 |
| native | folder_stack.repeat_open | busy | first_visible_change | ms | -20.97, -6.02, -3.976 | -6.02 |
| native | folder_stack.repeat_open | busy | visible_thumbnail | ms | -20.97, -6.02, -3.976 | -6.02 |
| native | folder_stack.repeat_open | small | first_visible_change | ms | 15.44, -6.578, 9.452 | 9.452 |
| native | folder_stack.repeat_open | small | visible_thumbnail | ms | 15.44, -6.578, 9.452 | 9.452 |
| native | menu.context | busy | first_visible_change | ms | -18.52, 1.002, 1.787 | 1.002 |
| native | menu.context | small | first_visible_change | ms | -9.46, -24.04, 21.49 | -9.46 |
| native | tooltip.applet.open | busy | first_visible_change | ms | 1.242, 0.2615, 2.874 | 1.242 |
| native | tooltip.applet.open | small | first_visible_change | ms | 1.281, 4.59, -15.71 | 1.281 |
| native | tooltip.launcher.open | busy | first_visible_change | ms | -3.161, -18.34, -0.2569 | -3.161 |
| native | tooltip.launcher.open | small | first_visible_change | ms | 4.061, -0.7428, -1.009 | -0.7428 |
| native | tooltip.reposition | busy | gtk_moved | ms | -0.08414, -0.03237, -0.009484 | -0.03237 |
| native | tooltip.reposition | small | gtk_moved | ms | -0.1478, 0.04054, -0.01724 | -0.01724 |
| native | tooltip.rich_applet.burst | busy | gtk_dispatch | ms | -2.138, -1.757, -1.37 | -1.757 |
| native | tooltip.rich_applet.burst | busy | gtk_last_tooltip_drawn | ms | 4.835, -2.935, -0.09853 | -0.09853 |
| native | tooltip.rich_applet.burst | busy | tooltip_builds | count | -7, -7, -7 | -7 |
| native | tooltip.rich_applet.burst | small | gtk_dispatch | ms | -1.596, -0.6104, 0.3369 | -0.6104 |
| native | tooltip.rich_applet.burst | small | gtk_last_tooltip_drawn | ms | 1.584, 0.06698, 2.315 | 1.584 |
| native | tooltip.rich_applet.burst | small | tooltip_builds | count | -2, -2, -2 | -2 |
| native | tooltip.rich_applet.open | busy | gtk_first_draw | ms | 0.7301, -1.081, 5.854 | 0.7301 |
| native | tooltip.rich_applet.open | small | gtk_first_draw | ms | 5.809, -15.69, 8.034 | 5.809 |
| native | tooltip.sweep.initial | busy | first_visible_change | ms | 10.61, -4.341, 0.5361 | 0.5361 |
| native | tooltip.sweep.initial | small | first_visible_change | ms | 2.35, -1.481, -0.4584 | -0.4584 |
| native | tooltip.sweep.reference | busy | first_visible_change | ms | 0.45, 1.064, 0.1998 | 0.45 |
| native | tooltip.sweep.reference | small | first_visible_change | ms | -2.928, -0.934, -0.5998 | -0.934 |
| native | tooltip.sweep.replacement | busy | expected_content | ms | 4.53, 0.6759, 5.99 | 4.53 |
| native | tooltip.sweep.replacement | busy | first_visible_change | ms | 34.24, 12.99, 1.325 | 12.99 |
| native | tooltip.sweep.replacement | small | expected_content | ms | -15.17, -8.215, 5.698 | -8.215 |
| native | tooltip.sweep.replacement | small | first_visible_change | ms | 9.958, 13.6, 2.431 | 9.958 |
| native | window.launch | busy | window_state | ms | -76.66, 4.515, 31.24 | 4.515 |
| native | window.launch | small | window_state | ms | 62.19, -21.97, 21.57 | 21.57 |
| native | window.minimize | busy | window_state | ms | -0.1972, -0.1111, -0.02131 | -0.1111 |
| native | window.minimize | small | window_state | ms | -0.1849, 0.06621, -0.8 | -0.1849 |
| native | window.restore | busy | window_state | ms | 2.3, -0.3769, -0.3888 | -0.3769 |
| native | window.restore | small | window_state | ms | 0.1135, -8.167, -8.906 | -8.167 |
| native | window_preview.1_windows | small | captured_thumbnail | ms | -10.87, -10.69, -12.33 | -10.87 |
| native | window_preview.1_windows | small | first_visible_change | ms | -10.87, -10.69, -12.33 | -10.87 |
| native | window_preview.2_windows | busy | captured_thumbnail | ms | 0.2268, -1.794, 13.8 | 0.2268 |
| native | window_preview.2_windows | busy | first_visible_change | ms | 0.2268, -1.794, 13.8 | 0.2268 |
| native | window_preview.build | busy | gtk_cards | ms | 3.78, 1.038, 1.029 | 1.038 |
| native | window_preview.build | small | gtk_cards | ms | -0.7448, -4.686, -0.224 | -0.7448 |
| native | window_preview.fallback | busy | gtk_cards | ms | 0.883, -0.07896, 1.65 | 0.883 |
| native | window_preview.fallback | small | gtk_cards | ms | -1.169, -3.971, 1.174 | -1.169 |
| native | window_preview.reopen | busy | gtk_cards | ms | 1.459, -1.269, 0.8384 | 0.8384 |
| native | window_preview.reopen | small | gtk_cards | ms | -0.7612, -0.8939, 2.197 | -0.7612 |
| native | window_preview.update | busy | gtk_cards | ms | -0.3694, -1.112, 0.5671 | -0.3694 |
| native | window_preview.update | small | gtk_cards | ms | 0.01018, -1.64, 4.128 | 0.01018 |
