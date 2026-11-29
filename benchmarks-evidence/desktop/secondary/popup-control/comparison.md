# Paired benchmark experiment

Host **secondary**, topic **popups**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `013d1fc891a4bb91990a082c8df11b62caa80177`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | applet_stack.first_open | busy | gtk_selectable_entry_drawn | ms | -4.133, -2.758 | -3.446 |
| native | applet_stack.first_open | small | gtk_selectable_entry_drawn | ms | -8.043, 5.224 | -1.409 |
| native | applet_stack.prewarm | busy | gtk_layout | ms | -0.04129, -0.08688 | -0.06409 |
| native | applet_stack.prewarm | small | gtk_layout | ms | -0.09282, -0.3461 | -0.2194 |
| native | applet_stack.prewarmed_open | busy | gtk_selectable_entry_drawn | ms | 3.446, 0.4588 | 1.952 |
| native | applet_stack.prewarmed_open | small | gtk_selectable_entry_drawn | ms | 7.129, 1.312 | 4.22 |
| native | applet_stack.refresh | busy | gtk_reconcile | ms | -2.212, 0.8103 | -0.7007 |
| native | applet_stack.refresh | small | gtk_reconcile | ms | -1.493, -3.91 | -2.702 |
| native | applet_stack.repeat_open | busy | gtk_selectable_entry_drawn | ms | 0.01592, 1.639 | 0.8273 |
| native | applet_stack.repeat_open | small | gtk_selectable_entry_drawn | ms | -6.702, 4.016 | -1.343 |
| native | applet_stack.scroll | busy | gtk_scrolled_draw | ms | -5.626, 4.154 | -0.7358 |
| native | folder_stack.first_open | busy | first_visible_change | ms | -0.8831, -13.72 | -7.3 |
| native | folder_stack.first_open | busy | visible_thumbnail | ms | -0.8831, -13.72 | -7.3 |
| native | folder_stack.first_open | small | first_visible_change | ms | -6.971, 34.65 | 13.84 |
| native | folder_stack.first_open | small | visible_thumbnail | ms | -6.971, 34.65 | 13.84 |
| native | folder_stack.repeat_open | busy | first_visible_change | ms | -9.545, -35.16 | -22.35 |
| native | folder_stack.repeat_open | busy | visible_thumbnail | ms | -9.545, -35.16 | -22.35 |
| native | folder_stack.repeat_open | small | first_visible_change | ms | -13.65, -7.317 | -10.49 |
| native | folder_stack.repeat_open | small | visible_thumbnail | ms | -13.65, -7.317 | -10.49 |
| native | menu.context | busy | first_visible_change | ms | -18.08, 17.94 | -0.06646 |
| native | menu.context | small | first_visible_change | ms | -0.505, 9.926 | 4.71 |
| native | tooltip.applet.open | busy | first_visible_change | ms | -7.497, 2.468 | -2.514 |
| native | tooltip.applet.open | small | first_visible_change | ms | -0.1238, 16.19 | 8.031 |
| native | tooltip.launcher.open | busy | first_visible_change | ms | 6.722, -5.246 | 0.7381 |
| native | tooltip.launcher.open | small | first_visible_change | ms | 5.836, -2.6 | 1.618 |
| native | tooltip.reposition | busy | gtk_moved | ms | -0.4291, 0.1289 | -0.1501 |
| native | tooltip.reposition | small | gtk_moved | ms | 0.0246, -0.4336 | -0.2045 |
| native | tooltip.rich_applet.burst | busy | gtk_dispatch | ms | -0.3975, 0.2864 | -0.05553 |
| native | tooltip.rich_applet.burst | busy | gtk_last_tooltip_drawn | ms | 5.98, 1.684 | 3.832 |
| native | tooltip.rich_applet.burst | busy | tooltip_builds | count | 0, 0 | 0 |
| native | tooltip.rich_applet.burst | small | gtk_dispatch | ms | -0.4245, -0.5401 | -0.4823 |
| native | tooltip.rich_applet.burst | small | gtk_last_tooltip_drawn | ms | -1.327, 4.594 | 1.634 |
| native | tooltip.rich_applet.burst | small | tooltip_builds | count | 0, 0 | 0 |
| native | tooltip.rich_applet.open | busy | gtk_first_draw | ms | -3.616, 2.225 | -0.6955 |
| native | tooltip.rich_applet.open | small | gtk_first_draw | ms | 7.787, -15.52 | -3.866 |
| native | tooltip.sweep.initial | busy | first_visible_change | ms | 40.8, 1.621 | 21.21 |
| native | tooltip.sweep.initial | small | first_visible_change | ms | -1.44, 16.34 | 7.452 |
| native | tooltip.sweep.reference | busy | first_visible_change | ms | 38.09, -9.541 | 14.27 |
| native | tooltip.sweep.reference | small | first_visible_change | ms | -9.399, 5.475 | -1.962 |
| native | tooltip.sweep.replacement | busy | expected_content | ms | -31.7, -17.72 | -24.71 |
| native | tooltip.sweep.replacement | busy | first_visible_change | ms | 5.416, 5.167 | 5.291 |
| native | tooltip.sweep.replacement | small | expected_content | ms | -7.756, -0.7425 | -4.249 |
| native | tooltip.sweep.replacement | small | first_visible_change | ms | -9.647, -6.637 | -8.142 |
| native | window.launch | busy | window_state | ms | -78.47, -115.8 | -97.13 |
| native | window.launch | small | window_state | ms | -81.04, -74.65 | -77.85 |
| native | window.minimize | busy | window_state | ms | -4.712, -0.07464 | -2.393 |
| native | window.minimize | small | window_state | ms | 1.114, 0.558 | 0.8359 |
| native | window.restore | busy | window_state | ms | -11.1, 11.2 | 0.05238 |
| native | window.restore | small | window_state | ms | -0.2329, 1.859 | 0.8133 |
| native | window_preview.1_windows | small | captured_thumbnail | ms | 3.425, -12.87 | -4.72 |
| native | window_preview.1_windows | small | first_visible_change | ms | 3.425, -12.87 | -4.72 |
| native | window_preview.2_windows | busy | captured_thumbnail | ms | 7.732, -1.056 | 3.338 |
| native | window_preview.2_windows | busy | first_visible_change | ms | 7.732, -1.056 | 3.338 |
| native | window_preview.build | busy | gtk_cards | ms | -8.147, 0.1954 | -3.976 |
| native | window_preview.build | small | gtk_cards | ms | -1.413, -3.621 | -2.517 |
| native | window_preview.fallback | busy | gtk_cards | ms | -2.417, 0.2314 | -1.093 |
| native | window_preview.fallback | small | gtk_cards | ms | -0.5128, 0.07184 | -0.2205 |
| native | window_preview.reopen | busy | gtk_cards | ms | -4.618, 7.568 | 1.475 |
| native | window_preview.reopen | small | gtk_cards | ms | -3.92, 0.8791 | -1.521 |
| native | window_preview.update | busy | gtk_cards | ms | -0.8478, 2.889 | 1.021 |
| native | window_preview.update | small | gtk_cards | ms | -0.7656, 0.1238 | -0.3209 |
