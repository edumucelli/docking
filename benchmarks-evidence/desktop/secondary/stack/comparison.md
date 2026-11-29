# Paired benchmark experiment

Host **secondary**, topic **popups**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `dcf50e3fe773d8ec5b183654d509521256ea667f`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | applet_stack.first_open | busy | gtk_selectable_entry_drawn | ms | 0.1292, 4.33 | 2.229 |
| native | applet_stack.first_open | small | gtk_selectable_entry_drawn | ms | 2.279, 7.97 | 5.124 |
| native | applet_stack.prewarm | busy | gtk_layout | ms | 0.08945, 1.281 | 0.6854 |
| native | applet_stack.prewarm | small | gtk_layout | ms | -0.01144, -0.04527 | -0.02836 |
| native | applet_stack.prewarmed_open | busy | gtk_selectable_entry_drawn | ms | -0.1192, 3.72 | 1.8 |
| native | applet_stack.prewarmed_open | small | gtk_selectable_entry_drawn | ms | 7.316, -2.146 | 2.585 |
| native | applet_stack.refresh | busy | gtk_reconcile | ms | 2.636, 2.019 | 2.328 |
| native | applet_stack.refresh | small | gtk_reconcile | ms | -0.08324, -0.1855 | -0.1344 |
| native | applet_stack.repeat_open | busy | gtk_selectable_entry_drawn | ms | 7.233, 4.168 | 5.701 |
| native | applet_stack.repeat_open | small | gtk_selectable_entry_drawn | ms | -1.039, -0.03302 | -0.5361 |
| native | applet_stack.scroll | busy | gtk_scrolled_draw | ms | 0.8219, -1.529 | -0.3534 |
| native | folder_stack.first_open | busy | first_visible_change | ms | -0.1626, 36.04 | 17.94 |
| native | folder_stack.first_open | busy | visible_thumbnail | ms | -0.1626, 36.04 | 17.94 |
| native | folder_stack.first_open | small | first_visible_change | ms | 3.342, -20.49 | -8.573 |
| native | folder_stack.first_open | small | visible_thumbnail | ms | 3.342, -20.49 | -8.573 |
| native | folder_stack.repeat_open | busy | first_visible_change | ms | 2.438, 0.2511 | 1.345 |
| native | folder_stack.repeat_open | busy | visible_thumbnail | ms | 2.438, 0.2511 | 1.345 |
| native | folder_stack.repeat_open | small | first_visible_change | ms | 4.56, -3.843 | 0.3586 |
| native | folder_stack.repeat_open | small | visible_thumbnail | ms | 4.56, -3.843 | 0.3586 |
| native | menu.context | busy | first_visible_change | ms | -7.93, 31.14 | 11.6 |
| native | menu.context | small | first_visible_change | ms | -17.71, -14.21 | -15.96 |
| native | tooltip.applet.open | busy | first_visible_change | ms | 1.745, 6.108 | 3.927 |
| native | tooltip.applet.open | small | first_visible_change | ms | -3.951, -1.968 | -2.96 |
| native | tooltip.launcher.open | busy | first_visible_change | ms | 3.145, -42.85 | -19.85 |
| native | tooltip.launcher.open | small | first_visible_change | ms | 5.492, 1.594 | 3.543 |
| native | tooltip.reposition | busy | gtk_moved | ms | -0.05922, -0.3905 | -0.2249 |
| native | tooltip.reposition | small | gtk_moved | ms | -0.01351, -0.08806 | -0.05078 |
| native | tooltip.rich_applet.burst | busy | gtk_dispatch | ms | 0.09713, -1.453 | -0.678 |
| native | tooltip.rich_applet.burst | busy | gtk_last_tooltip_drawn | ms | 0.254, -2.456 | -1.101 |
| native | tooltip.rich_applet.burst | busy | tooltip_builds | count | 0, 0 | 0 |
| native | tooltip.rich_applet.burst | small | gtk_dispatch | ms | 0.04307, 0.02069 | 0.03188 |
| native | tooltip.rich_applet.burst | small | gtk_last_tooltip_drawn | ms | -0.3155, -0.7376 | -0.5266 |
| native | tooltip.rich_applet.burst | small | tooltip_builds | count | 0, 0 | 0 |
| native | tooltip.rich_applet.open | busy | gtk_first_draw | ms | -0.4428, 3.888 | 1.723 |
| native | tooltip.rich_applet.open | small | gtk_first_draw | ms | -1.227, -0.934 | -1.08 |
| native | tooltip.sweep.initial | busy | first_visible_change | ms | 5.931, 5.766 | 5.849 |
| native | tooltip.sweep.initial | small | first_visible_change | ms | -21.33, 5.927 | -7.704 |
| native | tooltip.sweep.reference | busy | first_visible_change | ms | -17.04, 0.3109 | -8.364 |
| native | tooltip.sweep.reference | small | first_visible_change | ms | 2.421, -0.8965 | 0.7621 |
| native | tooltip.sweep.replacement | busy | expected_content | ms | -24.78, 35.64 | 5.428 |
| native | tooltip.sweep.replacement | busy | first_visible_change | ms | -9.956, 21.74 | 5.894 |
| native | tooltip.sweep.replacement | small | expected_content | ms | -1.194, 2.523 | 0.6644 |
| native | tooltip.sweep.replacement | small | first_visible_change | ms | -9.74, 5.661 | -2.04 |
| native | window.launch | busy | window_state | ms | -29.72, 98.38 | 34.33 |
| native | window.launch | small | window_state | ms | 20.75, 31.32 | 26.04 |
| native | window.minimize | busy | window_state | ms | -0.4854, 0.8911 | 0.2029 |
| native | window.minimize | small | window_state | ms | 2.719, -0.07726 | 1.321 |
| native | window.restore | busy | window_state | ms | 13.09, 2.443 | 7.767 |
| native | window.restore | small | window_state | ms | -0.6335, -5.791 | -3.212 |
| native | window_preview.1_windows | small | captured_thumbnail | ms | 25.25, -21.57 | 1.839 |
| native | window_preview.1_windows | small | first_visible_change | ms | 25.25, -21.57 | 1.839 |
| native | window_preview.2_windows | busy | captured_thumbnail | ms | -6.763, 17.04 | 5.137 |
| native | window_preview.2_windows | busy | first_visible_change | ms | -6.763, 17.04 | 5.137 |
| native | window_preview.build | busy | gtk_cards | ms | 3.27, -2.658 | 0.3061 |
| native | window_preview.build | small | gtk_cards | ms | -2.072, 3.578 | 0.7526 |
| native | window_preview.fallback | busy | gtk_cards | ms | 2.867, -0.285 | 1.291 |
| native | window_preview.fallback | small | gtk_cards | ms | -12.41, 2.945 | -4.731 |
| native | window_preview.reopen | busy | gtk_cards | ms | 13.47, 0.1259 | 6.799 |
| native | window_preview.reopen | small | gtk_cards | ms | 1.293, 0.9615 | 1.127 |
| native | window_preview.update | busy | gtk_cards | ms | 4.295, 1.012 | 2.654 |
| native | window_preview.update | small | gtk_cards | ms | 2.17, 1.051 | 1.611 |
