# Paired benchmark experiment

Host **primary**, topic **popups**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `013d1fc891a4bb91990a082c8df11b62caa80177`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | applet_stack.first_open | busy | gtk_selectable_entry_drawn | ms | 4.201, -1.536 | 1.332 |
| native | applet_stack.first_open | small | gtk_selectable_entry_drawn | ms | -1.886, 1.852 | -0.01682 |
| native | applet_stack.prewarm | busy | gtk_layout | ms | -0.07536, -0.4358 | -0.2556 |
| native | applet_stack.prewarm | small | gtk_layout | ms | 0.0991, 0.02167 | 0.06039 |
| native | applet_stack.prewarmed_open | busy | gtk_selectable_entry_drawn | ms | 3.504, -0.5133 | 1.495 |
| native | applet_stack.prewarmed_open | small | gtk_selectable_entry_drawn | ms | 0.242, -4.493 | -2.125 |
| native | applet_stack.refresh | busy | gtk_reconcile | ms | 0.287, 1.938 | 1.113 |
| native | applet_stack.refresh | small | gtk_reconcile | ms | 0.3103, 0.8108 | 0.5605 |
| native | applet_stack.repeat_open | busy | gtk_selectable_entry_drawn | ms | -4.241, 0.5514 | -1.845 |
| native | applet_stack.repeat_open | small | gtk_selectable_entry_drawn | ms | 2.066, -1.132 | 0.4667 |
| native | applet_stack.scroll | busy | gtk_scrolled_draw | ms | -0.3377, 0.1094 | -0.1141 |
| native | folder_stack.first_open | busy | first_visible_change | ms | 7.346, -3.345 | 2.001 |
| native | folder_stack.first_open | busy | visible_thumbnail | ms | 7.346, -3.345 | 2.001 |
| native | folder_stack.first_open | small | first_visible_change | ms | -2.321, -6.388 | -4.354 |
| native | folder_stack.first_open | small | visible_thumbnail | ms | -2.321, -6.388 | -4.354 |
| native | folder_stack.repeat_open | busy | first_visible_change | ms | 7.264, -4.793 | 1.235 |
| native | folder_stack.repeat_open | busy | visible_thumbnail | ms | 7.264, -4.793 | 1.235 |
| native | folder_stack.repeat_open | small | first_visible_change | ms | 11.31, 5.893 | 8.6 |
| native | folder_stack.repeat_open | small | visible_thumbnail | ms | 11.31, 5.893 | 8.6 |
| native | menu.context | busy | first_visible_change | ms | 7.822, -5.937 | 0.9421 |
| native | menu.context | small | first_visible_change | ms | -0.2707, 15.44 | 7.583 |
| native | tooltip.applet.open | busy | first_visible_change | ms | -5.137, -1.19 | -3.164 |
| native | tooltip.applet.open | small | first_visible_change | ms | 7.34, 3.93 | 5.635 |
| native | tooltip.launcher.open | busy | first_visible_change | ms | 1.722, -11.55 | -4.914 |
| native | tooltip.launcher.open | small | first_visible_change | ms | 2.633, -5.739 | -1.553 |
| native | tooltip.reposition | busy | gtk_moved | ms | 0.002092, 0.04878 | 0.02544 |
| native | tooltip.reposition | small | gtk_moved | ms | 0.3829, -0.09809 | 0.1424 |
| native | tooltip.rich_applet.burst | busy | gtk_dispatch | ms | 0.5512, 0.3674 | 0.4593 |
| native | tooltip.rich_applet.burst | busy | gtk_last_tooltip_drawn | ms | 4.651, 0.03222 | 2.342 |
| native | tooltip.rich_applet.burst | busy | tooltip_builds | count | 0, 0 | 0 |
| native | tooltip.rich_applet.burst | small | gtk_dispatch | ms | 0.9888, -1.111 | -0.06094 |
| native | tooltip.rich_applet.burst | small | gtk_last_tooltip_drawn | ms | -0.02145, 4.253 | 2.116 |
| native | tooltip.rich_applet.burst | small | tooltip_builds | count | 0, 0 | 0 |
| native | tooltip.rich_applet.open | busy | gtk_first_draw | ms | -1.65, -0.854 | -1.252 |
| native | tooltip.rich_applet.open | small | gtk_first_draw | ms | -24.45, -2.503 | -13.48 |
| native | tooltip.sweep.initial | busy | first_visible_change | ms | 0.2415, -3.686 | -1.722 |
| native | tooltip.sweep.initial | small | first_visible_change | ms | -1.473, -2.964 | -2.218 |
| native | tooltip.sweep.reference | busy | first_visible_change | ms | -4.874, 0.9524 | -1.961 |
| native | tooltip.sweep.reference | small | first_visible_change | ms | 3.876, 0.7822 | 2.329 |
| native | tooltip.sweep.replacement | busy | expected_content | ms | -5.724, -1.175 | -3.45 |
| native | tooltip.sweep.replacement | busy | first_visible_change | ms | -24.43, -0.6661 | -12.55 |
| native | tooltip.sweep.replacement | small | expected_content | ms | -19.2, 8.542 | -5.331 |
| native | tooltip.sweep.replacement | small | first_visible_change | ms | 2.908, -8.949 | -3.021 |
| native | window.launch | busy | window_state | ms | 67.15, -156.1 | -44.49 |
| native | window.launch | small | window_state | ms | 71.83, 68.67 | 70.25 |
| native | window.minimize | busy | window_state | ms | 1.354, -1.26 | 0.0469 |
| native | window.minimize | small | window_state | ms | 0.5205, 1.449 | 0.9848 |
| native | window.restore | busy | window_state | ms | -3.348, -7.889 | -5.618 |
| native | window.restore | small | window_state | ms | 1.255, 12.21 | 6.734 |
| native | window_preview.1_windows | small | captured_thumbnail | ms | -7.018, 5.424 | -0.7968 |
| native | window_preview.1_windows | small | first_visible_change | ms | -7.018, 5.424 | -0.7968 |
| native | window_preview.2_windows | busy | captured_thumbnail | ms | 22.21, 2.156 | 12.18 |
| native | window_preview.2_windows | busy | first_visible_change | ms | 22.21, 2.156 | 12.18 |
| native | window_preview.build | busy | gtk_cards | ms | 0.216, 2.818 | 1.517 |
| native | window_preview.build | small | gtk_cards | ms | 3.937, -1.149 | 1.394 |
| native | window_preview.fallback | busy | gtk_cards | ms | 0.1834, 0.3521 | 0.2677 |
| native | window_preview.fallback | small | gtk_cards | ms | -2.836, -0.69 | -1.763 |
| native | window_preview.reopen | busy | gtk_cards | ms | 0.3394, 3.117 | 1.728 |
| native | window_preview.reopen | small | gtk_cards | ms | 2.529, -0.1581 | 1.185 |
| native | window_preview.update | busy | gtk_cards | ms | 1.038, 1.737 | 1.387 |
| native | window_preview.update | small | gtk_cards | ms | 2.989, -0.5787 | 1.205 |
