# Paired benchmark experiment

Host **secondary**, topic **popups**. Baseline `c2898835400c872022e105498a5ef9fc46e55f40` and candidate `53b30023d4caafd5a98465b730570078b12f9ddf`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | applet_stack.first_open | busy | gtk_selectable_entry_drawn | ms | 10.6, -0.1643 | 5.218 |
| native | applet_stack.first_open | small | gtk_selectable_entry_drawn | ms | 1.95, -1.269 | 0.3403 |
| native | applet_stack.prewarm | busy | gtk_layout | ms | -0.3325, 0.2226 | -0.05497 |
| native | applet_stack.prewarm | small | gtk_layout | ms | -0.1204, 0.04461 | -0.03787 |
| native | applet_stack.prewarmed_open | busy | gtk_selectable_entry_drawn | ms | 3.277, -6.649 | -1.686 |
| native | applet_stack.prewarmed_open | small | gtk_selectable_entry_drawn | ms | 0.5319, 2.882 | 1.707 |
| native | applet_stack.refresh | busy | gtk_reconcile | ms | -0.5567, 0.7479 | 0.09558 |
| native | applet_stack.refresh | small | gtk_reconcile | ms | -0.7422, 2.33 | 0.794 |
| native | applet_stack.repeat_open | busy | gtk_selectable_entry_drawn | ms | -2.854, 2.484 | -0.185 |
| native | applet_stack.repeat_open | small | gtk_selectable_entry_drawn | ms | -5.07, 7.297 | 1.114 |
| native | applet_stack.scroll | busy | gtk_scrolled_draw | ms | -0.1109, 1.566 | 0.7277 |
| native | folder_stack.first_open | busy | first_visible_change | ms | 12.81, -11.9 | 0.4573 |
| native | folder_stack.first_open | busy | visible_thumbnail | ms | 12.81, -11.9 | 0.4573 |
| native | folder_stack.first_open | small | first_visible_change | ms | -0.3235, -18.01 | -9.169 |
| native | folder_stack.first_open | small | visible_thumbnail | ms | -0.3235, -18.01 | -9.169 |
| native | folder_stack.repeat_open | busy | first_visible_change | ms | -8.132, -1.608 | -4.87 |
| native | folder_stack.repeat_open | busy | visible_thumbnail | ms | -8.132, -1.608 | -4.87 |
| native | folder_stack.repeat_open | small | first_visible_change | ms | -4.191, -16.2 | -10.2 |
| native | folder_stack.repeat_open | small | visible_thumbnail | ms | -4.191, -16.2 | -10.2 |
| native | menu.context | busy | first_visible_change | ms | -1.679, -8.378 | -5.028 |
| native | menu.context | small | first_visible_change | ms | -16.39, -21.54 | -18.97 |
| native | tooltip.applet.open | busy | first_visible_change | ms | -2.519, 30.91 | 14.19 |
| native | tooltip.applet.open | small | first_visible_change | ms | -5.133, -3.175 | -4.154 |
| native | tooltip.launcher.open | busy | first_visible_change | ms | 9.929, 18.51 | 14.22 |
| native | tooltip.launcher.open | small | first_visible_change | ms | 0.3261, 3.25 | 1.788 |
| native | tooltip.reposition | busy | gtk_moved | ms | 0.1379, 0.172 | 0.1549 |
| native | tooltip.reposition | small | gtk_moved | ms | -0.2831, -0.3808 | -0.332 |
| native | tooltip.rich_applet.burst | busy | gtk_dispatch | ms | -0.8797, -1.433 | -1.156 |
| native | tooltip.rich_applet.burst | busy | gtk_last_tooltip_drawn | ms | -0.009573, -2.437 | -1.223 |
| native | tooltip.rich_applet.burst | busy | tooltip_builds | count | -7, -7 | -7 |
| native | tooltip.rich_applet.burst | small | gtk_dispatch | ms | 0.1021, -0.7787 | -0.3383 |
| native | tooltip.rich_applet.burst | small | gtk_last_tooltip_drawn | ms | -3.978, 1.374 | -1.302 |
| native | tooltip.rich_applet.burst | small | tooltip_builds | count | -2, -2 | -2 |
| native | tooltip.rich_applet.open | busy | gtk_first_draw | ms | 3.056, 6.238 | 4.647 |
| native | tooltip.rich_applet.open | small | gtk_first_draw | ms | 0.9002, -24.27 | -11.68 |
| native | tooltip.sweep.initial | busy | first_visible_change | ms | 2.57, -6.37 | -1.9 |
| native | tooltip.sweep.initial | small | first_visible_change | ms | 6.566, -5.058 | 0.754 |
| native | tooltip.sweep.reference | busy | first_visible_change | ms | 5.7, -3.232 | 1.234 |
| native | tooltip.sweep.reference | small | first_visible_change | ms | -1.502, 2.296 | 0.3969 |
| native | tooltip.sweep.replacement | busy | expected_content | ms | 10.22, -34.73 | -12.25 |
| native | tooltip.sweep.replacement | busy | first_visible_change | ms | 43.1, -54.11 | -5.502 |
| native | tooltip.sweep.replacement | small | expected_content | ms | -1.13, -7.045 | -4.088 |
| native | tooltip.sweep.replacement | small | first_visible_change | ms | -1.13, 5.147 | 2.009 |
| native | window.launch | busy | window_state | ms | 135.3, -11.67 | 61.8 |
| native | window.launch | small | window_state | ms | -60.56, -4.287 | -32.42 |
| native | window.minimize | busy | window_state | ms | -0.08203, -0.33 | -0.206 |
| native | window.minimize | small | window_state | ms | 2.717, -0.8644 | 0.9266 |
| native | window.restore | busy | window_state | ms | 8.043, 9.089 | 8.566 |
| native | window.restore | small | window_state | ms | -6.598, -9.598 | -8.098 |
| native | window_preview.1_windows | small | captured_thumbnail | ms | -0.0773, -21.64 | -10.86 |
| native | window_preview.1_windows | small | first_visible_change | ms | -0.0773, -21.64 | -10.86 |
| native | window_preview.2_windows | busy | captured_thumbnail | ms | -15.69, -10.23 | -12.96 |
| native | window_preview.2_windows | busy | first_visible_change | ms | -15.69, -10.23 | -12.96 |
| native | window_preview.build | busy | gtk_cards | ms | -1.732, -2.845 | -2.289 |
| native | window_preview.build | small | gtk_cards | ms | 6.121, -1.073 | 2.524 |
| native | window_preview.fallback | busy | gtk_cards | ms | 0.2924, -4.923 | -2.315 |
| native | window_preview.fallback | small | gtk_cards | ms | 10.09, 2.002 | 6.045 |
| native | window_preview.reopen | busy | gtk_cards | ms | 0.3053, -0.4853 | -0.09 |
| native | window_preview.reopen | small | gtk_cards | ms | 4.211, 1.038 | 2.624 |
| native | window_preview.update | busy | gtk_cards | ms | 1.136, -2.592 | -0.7282 |
| native | window_preview.update | small | gtk_cards | ms | 3.839, 1.099 | 2.469 |
