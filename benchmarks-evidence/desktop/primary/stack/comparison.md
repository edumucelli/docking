# Paired benchmark experiment

Host **primary**, topic **popups**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `dcf50e3fe773d8ec5b183654d509521256ea667f`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | applet_stack.first_open | busy | gtk_selectable_entry_drawn | ms | 1.152, 2.877 | 2.014 |
| native | applet_stack.first_open | small | gtk_selectable_entry_drawn | ms | 0.4845, -0.6362 | -0.07586 |
| native | applet_stack.prewarm | busy | gtk_layout | ms | -0.03474, 0.3946 | 0.1799 |
| native | applet_stack.prewarm | small | gtk_layout | ms | -0.1671, 0.04395 | -0.06156 |
| native | applet_stack.prewarmed_open | busy | gtk_selectable_entry_drawn | ms | -0.5999, -5.012 | -2.806 |
| native | applet_stack.prewarmed_open | small | gtk_selectable_entry_drawn | ms | -0.08665, 0.3988 | 0.1561 |
| native | applet_stack.refresh | busy | gtk_reconcile | ms | 0.3278, 0.9834 | 0.6556 |
| native | applet_stack.refresh | small | gtk_reconcile | ms | -1.935, -1.324 | -1.63 |
| native | applet_stack.repeat_open | busy | gtk_selectable_entry_drawn | ms | 1.299, 0.9992 | 1.149 |
| native | applet_stack.repeat_open | small | gtk_selectable_entry_drawn | ms | 1.698, 0.2982 | 0.9981 |
| native | applet_stack.scroll | busy | gtk_scrolled_draw | ms | -6.775, -7.377 | -7.076 |
| native | folder_stack.first_open | busy | first_visible_change | ms | -11.4, 1.105 | -5.15 |
| native | folder_stack.first_open | busy | visible_thumbnail | ms | -11.4, 1.105 | -5.15 |
| native | folder_stack.first_open | small | first_visible_change | ms | 3.72, -7.822 | -2.051 |
| native | folder_stack.first_open | small | visible_thumbnail | ms | 3.72, -7.822 | -2.051 |
| native | folder_stack.repeat_open | busy | first_visible_change | ms | -9.474, -3.364 | -6.419 |
| native | folder_stack.repeat_open | busy | visible_thumbnail | ms | -9.474, -3.364 | -6.419 |
| native | folder_stack.repeat_open | small | first_visible_change | ms | 4.608, -1.521 | 1.543 |
| native | folder_stack.repeat_open | small | visible_thumbnail | ms | 4.608, -1.521 | 1.543 |
| native | menu.context | busy | first_visible_change | ms | -1.425, -1.79 | -1.607 |
| native | menu.context | small | first_visible_change | ms | -0.6362, -0.03777 | -0.337 |
| native | tooltip.applet.open | busy | first_visible_change | ms | -1.071, 1.123 | 0.02612 |
| native | tooltip.applet.open | small | first_visible_change | ms | 2.463, 6.182 | 4.323 |
| native | tooltip.launcher.open | busy | first_visible_change | ms | -3.792, -9.726 | -6.759 |
| native | tooltip.launcher.open | small | first_visible_change | ms | 5.914, -6.391 | -0.2383 |
| native | tooltip.reposition | busy | gtk_moved | ms | 0.04394, 0.03282 | 0.03838 |
| native | tooltip.reposition | small | gtk_moved | ms | 0.03503, -0.002681 | 0.01618 |
| native | tooltip.rich_applet.burst | busy | gtk_dispatch | ms | 0.09705, 0.09335 | 0.0952 |
| native | tooltip.rich_applet.burst | busy | gtk_last_tooltip_drawn | ms | -0.702, -0.5308 | -0.6164 |
| native | tooltip.rich_applet.burst | busy | tooltip_builds | count | 0, 0 | 0 |
| native | tooltip.rich_applet.burst | small | gtk_dispatch | ms | 0.2147, -0.3621 | -0.07368 |
| native | tooltip.rich_applet.burst | small | gtk_last_tooltip_drawn | ms | -2.731, -2.036 | -2.384 |
| native | tooltip.rich_applet.burst | small | tooltip_builds | count | 0, 0 | 0 |
| native | tooltip.rich_applet.open | busy | gtk_first_draw | ms | 7.912, 1.957 | 4.934 |
| native | tooltip.rich_applet.open | small | gtk_first_draw | ms | 6.51, -0.04715 | 3.231 |
| native | tooltip.sweep.initial | busy | first_visible_change | ms | 1.869, -0.7966 | 0.5361 |
| native | tooltip.sweep.initial | small | first_visible_change | ms | 2.478, 2.082 | 2.28 |
| native | tooltip.sweep.reference | busy | first_visible_change | ms | -0.4338, 1.567 | 0.5667 |
| native | tooltip.sweep.reference | small | first_visible_change | ms | -2.775, -1.632 | -2.203 |
| native | tooltip.sweep.replacement | busy | expected_content | ms | -4.833, 3.093 | -0.8702 |
| native | tooltip.sweep.replacement | busy | first_visible_change | ms | 0.913, -0.1275 | 0.3927 |
| native | tooltip.sweep.replacement | small | expected_content | ms | -4.328, -2.894 | -3.611 |
| native | tooltip.sweep.replacement | small | first_visible_change | ms | 2.199, 2.175 | 2.187 |
| native | window.launch | busy | window_state | ms | -34.63, 13.18 | -10.72 |
| native | window.launch | small | window_state | ms | -1.311, 4.04 | 1.364 |
| native | window.minimize | busy | window_state | ms | -0.2316, 0.2975 | 0.03297 |
| native | window.minimize | small | window_state | ms | 0.1418, -0.2186 | -0.03839 |
| native | window.restore | busy | window_state | ms | -18.46, 2.265 | -8.096 |
| native | window.restore | small | window_state | ms | -2.027, -2.649 | -2.338 |
| native | window_preview.1_windows | small | captured_thumbnail | ms | -11.11, -2.61 | -6.861 |
| native | window_preview.1_windows | small | first_visible_change | ms | -11.11, -2.61 | -6.861 |
| native | window_preview.2_windows | busy | captured_thumbnail | ms | -8.582, -15.43 | -12.01 |
| native | window_preview.2_windows | busy | first_visible_change | ms | -8.582, -15.43 | -12.01 |
| native | window_preview.build | busy | gtk_cards | ms | 0.7003, 1.883 | 1.292 |
| native | window_preview.build | small | gtk_cards | ms | 2.076, 3.164 | 2.62 |
| native | window_preview.fallback | busy | gtk_cards | ms | -0.311, 2.034 | 0.8613 |
| native | window_preview.fallback | small | gtk_cards | ms | 1.389, 0.4213 | 0.905 |
| native | window_preview.reopen | busy | gtk_cards | ms | 3.792, 0.7695 | 2.281 |
| native | window_preview.reopen | small | gtk_cards | ms | 1.868, -0.01822 | 0.9249 |
| native | window_preview.update | busy | gtk_cards | ms | 0.07295, 0.09442 | 0.08368 |
| native | window_preview.update | small | gtk_cards | ms | -0.03483, 0.5716 | 0.2684 |
