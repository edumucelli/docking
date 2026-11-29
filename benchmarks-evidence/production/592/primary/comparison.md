# Paired benchmark experiment

Host **primary**, topic **popups**. Baseline `c2898835400c872022e105498a5ef9fc46e55f40` and candidate `53b30023d4caafd5a98465b730570078b12f9ddf`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians. Incomplete native runs leave their deltas unavailable.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | applet_stack.first_open | busy | gtk_selectable_entry_drawn | ms | 0.5929, -0.4035 | 0.09469 |
| native | applet_stack.first_open | small | gtk_selectable_entry_drawn | ms | 0.8411, -0.2188 | 0.3111 |
| native | applet_stack.prewarm | busy | gtk_layout | ms | -0.08862, -0.1034 | -0.09603 |
| native | applet_stack.prewarm | small | gtk_layout | ms | -0.07204, -0.07028 | -0.07116 |
| native | applet_stack.prewarmed_open | busy | gtk_selectable_entry_drawn | ms | -0.3127, 0.1176 | -0.09755 |
| native | applet_stack.prewarmed_open | small | gtk_selectable_entry_drawn | ms | -0.2508, -1.068 | -0.6593 |
| native | applet_stack.refresh | busy | gtk_reconcile | ms | 0.1352, -0.05709 | 0.03907 |
| native | applet_stack.refresh | small | gtk_reconcile | ms | 0.03999, 0.4849 | 0.2625 |
| native | applet_stack.repeat_open | busy | gtk_selectable_entry_drawn | ms | -0.2116, -0.4869 | -0.3492 |
| native | applet_stack.repeat_open | small | gtk_selectable_entry_drawn | ms | 2.886, -0.2362 | 1.325 |
| native | applet_stack.scroll | busy | gtk_scrolled_draw | ms | -0.01697, 0.1388 | 0.0609 |
| native | folder_stack.first_open | busy | first_visible_change | ms | -3.821, -5.452 | -4.637 |
| native | folder_stack.first_open | busy | visible_thumbnail | ms | -3.821, -5.452 | -4.637 |
| native | folder_stack.first_open | small | first_visible_change | ms | -37.13, 0.2451 | -18.44 |
| native | folder_stack.first_open | small | visible_thumbnail | ms | -37.13, 0.2451 | -18.44 |
| native | folder_stack.repeat_open | busy | first_visible_change | ms | 2.642, 4.277 | 3.459 |
| native | folder_stack.repeat_open | busy | visible_thumbnail | ms | 2.642, 4.277 | 3.459 |
| native | folder_stack.repeat_open | small | first_visible_change | ms | 4.92, -2.164 | 1.378 |
| native | folder_stack.repeat_open | small | visible_thumbnail | ms | 4.92, -2.164 | 1.378 |
| native | menu.context | busy | first_visible_change | ms | -11.71, -2.718 | -7.215 |
| native | menu.context | small | first_visible_change | ms | 0.1305, -0.1546 | -0.01203 |
| native | tooltip.applet.open | busy | first_visible_change | ms | 3.703, 46.3 | 25 |
| native | tooltip.applet.open | small | first_visible_change | ms | 0.7956, -0.318 | 0.2388 |
| native | tooltip.launcher.open | busy | first_visible_change | ms | -5.541, -0.773 | -3.157 |
| native | tooltip.launcher.open | small | first_visible_change | ms | 1.125, -5.981 | -2.428 |
| native | tooltip.reposition | busy | gtk_moved | ms | 0.001315, -0.04837 | -0.02353 |
| native | tooltip.reposition | small | gtk_moved | ms | 0.03693, 0.003489 | 0.02021 |
| native | tooltip.rich_applet.burst | busy | gtk_dispatch | ms | -0.5587, -1.062 | -0.8102 |
| native | tooltip.rich_applet.burst | busy | gtk_last_tooltip_drawn | ms | -0.2029, -0.8699 | -0.5364 |
| native | tooltip.rich_applet.burst | busy | tooltip_builds | count | -7, -7 | -7 |
| native | tooltip.rich_applet.burst | small | gtk_dispatch | ms | 0.07518, -0.3151 | -0.1199 |
| native | tooltip.rich_applet.burst | small | gtk_last_tooltip_drawn | ms | -1.16, 0.4134 | -0.3732 |
| native | tooltip.rich_applet.burst | small | tooltip_builds | count | -2, -2 | -2 |
| native | tooltip.rich_applet.open | busy | gtk_first_draw | ms | 3.175, -0.6214 | 1.277 |
| native | tooltip.rich_applet.open | small | gtk_first_draw | ms | 5.418, -0.6007 | 2.408 |
| native | tooltip.sweep.initial | busy | first_visible_change | ms | 0.6712, -0.1862 | 0.2425 |
| native | tooltip.sweep.initial | small | first_visible_change | ms | -4.728, -4.848 | -4.788 |
| native | tooltip.sweep.reference | busy | first_visible_change | ms | -0.3244, -7.031 | -3.678 |
| native | tooltip.sweep.reference | small | first_visible_change | ms | 0.1116, 11.36 | 5.735 |
| native | tooltip.sweep.replacement | busy | expected_content | ms | 4.459, 1.978 | 3.219 |
| native | tooltip.sweep.replacement | busy | first_visible_change | ms | 3.063, 4.871 | 3.967 |
| native | tooltip.sweep.replacement | small | expected_content | ms | 1.753, 6.039 | 3.896 |
| native | tooltip.sweep.replacement | small | first_visible_change | ms | 7.112, -11.94 | -2.416 |
| native | window.launch | busy | window_state | ms | 8.385, 10.7 | 9.545 |
| native | window.launch | small | window_state | ms | 31.34, -32.12 | -0.3897 |
| native | window.minimize | busy | window_state | ms | -0.03489, -0.002352 | -0.01862 |
| native | window.minimize | small | window_state | ms | 0.02975, 0.1999 | 0.1148 |
| native | window.restore | busy | window_state | ms | -0.6361, 0.05546 | -0.2903 |
| native | window.restore | small | window_state | ms | -1.494, -1.836 | -1.665 |
| native | window_preview.1_windows | small | captured_thumbnail | ms | -15.96, 2.996 | -6.482 |
| native | window_preview.1_windows | small | first_visible_change | ms | -15.96, 2.996 | -6.482 |
| native | window_preview.2_windows | busy | captured_thumbnail | ms | -4.903, 19.51 | 7.303 |
| native | window_preview.2_windows | busy | first_visible_change | ms | -4.903, 19.51 | 7.303 |
| native | window_preview.build | busy | gtk_cards | ms | 0.03835, 2.82 | 1.429 |
| native | window_preview.build | small | gtk_cards | ms | -2.754, 2.329 | -0.2125 |
| native | window_preview.fallback | busy | gtk_cards | ms | 0.5355, 1.349 | 0.9425 |
| native | window_preview.fallback | small | gtk_cards | ms | -2.558, 6.208 | 1.825 |
| native | window_preview.reopen | busy | gtk_cards | ms | 0.1357, 3.793 | 1.964 |
| native | window_preview.reopen | small | gtk_cards | ms | -0.4311, 0.6795 | 0.1242 |
| native | window_preview.update | busy | gtk_cards | ms | -0.7922, 1.585 | 0.3962 |
| native | window_preview.update | small | gtk_cards | ms | -1.004, 1.533 | 0.2648 |
