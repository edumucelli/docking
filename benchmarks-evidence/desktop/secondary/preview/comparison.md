# Paired benchmark experiment

Host **secondary**, topic **popups**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `46116bfad5c24614e8bab0935ec0fd0b02d6e5c3`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | applet_stack.first_open | busy | gtk_selectable_entry_drawn | ms | 5.351, 6.805 | 6.078 |
| native | applet_stack.first_open | small | gtk_selectable_entry_drawn | ms | -3.359, -5.753 | -4.556 |
| native | applet_stack.prewarm | busy | gtk_layout | ms | -0.02718, -0.04451 | -0.03585 |
| native | applet_stack.prewarm | small | gtk_layout | ms | -0.08383, -0.01642 | -0.05012 |
| native | applet_stack.prewarmed_open | busy | gtk_selectable_entry_drawn | ms | 0.1718, 1.836 | 1.004 |
| native | applet_stack.prewarmed_open | small | gtk_selectable_entry_drawn | ms | -0.2597, -7.831 | -4.045 |
| native | applet_stack.refresh | busy | gtk_reconcile | ms | 0.7547, -0.1955 | 0.2796 |
| native | applet_stack.refresh | small | gtk_reconcile | ms | -0.1418, -1.206 | -0.674 |
| native | applet_stack.repeat_open | busy | gtk_selectable_entry_drawn | ms | 0.4351, -1.652 | -0.6082 |
| native | applet_stack.repeat_open | small | gtk_selectable_entry_drawn | ms | 3.147, -0.1965 | 1.475 |
| native | applet_stack.scroll | busy | gtk_scrolled_draw | ms | -6.687, 8.083 | 0.6984 |
| native | folder_stack.first_open | busy | first_visible_change | ms | -7.492, 2.515 | -2.489 |
| native | folder_stack.first_open | busy | visible_thumbnail | ms | -7.492, 2.515 | -2.489 |
| native | folder_stack.first_open | small | first_visible_change | ms | -4.553, 2.061 | -1.246 |
| native | folder_stack.first_open | small | visible_thumbnail | ms | -4.553, 2.061 | -1.246 |
| native | folder_stack.repeat_open | busy | first_visible_change | ms | -1.886, 55.52 | 26.82 |
| native | folder_stack.repeat_open | busy | visible_thumbnail | ms | -1.886, 55.52 | 26.82 |
| native | folder_stack.repeat_open | small | first_visible_change | ms | -20.98, 2.518 | -9.23 |
| native | folder_stack.repeat_open | small | visible_thumbnail | ms | -20.98, 2.518 | -9.23 |
| native | menu.context | busy | first_visible_change | ms | 7.684, -5.614 | 1.035 |
| native | menu.context | small | first_visible_change | ms | 15.06, -7.119 | 3.971 |
| native | tooltip.applet.open | busy | first_visible_change | ms | -10.41, 1.494 | -4.46 |
| native | tooltip.applet.open | small | first_visible_change | ms | -2.439, 0.5196 | -0.9597 |
| native | tooltip.launcher.open | busy | first_visible_change | ms | -6.377, 2.463 | -1.957 |
| native | tooltip.launcher.open | small | first_visible_change | ms | 31.92, 4.466 | 18.19 |
| native | tooltip.reposition | busy | gtk_moved | ms | -0.01575, 0.6897 | 0.337 |
| native | tooltip.reposition | small | gtk_moved | ms | -0.001432, -0.1069 | -0.05418 |
| native | tooltip.rich_applet.burst | busy | gtk_dispatch | ms | 0.02927, 2.253 | 1.141 |
| native | tooltip.rich_applet.burst | busy | gtk_last_tooltip_drawn | ms | 0.2037, 9.414 | 4.809 |
| native | tooltip.rich_applet.burst | busy | tooltip_builds | count | 0, 0 | 0 |
| native | tooltip.rich_applet.burst | small | gtk_dispatch | ms | 0.1144, -0.3544 | -0.12 |
| native | tooltip.rich_applet.burst | small | gtk_last_tooltip_drawn | ms | -0.3522, -2.631 | -1.492 |
| native | tooltip.rich_applet.burst | small | tooltip_builds | count | 0, 0 | 0 |
| native | tooltip.rich_applet.open | busy | gtk_first_draw | ms | 0.7401, 4.032 | 2.386 |
| native | tooltip.rich_applet.open | small | gtk_first_draw | ms | 1.935, -4.459 | -1.262 |
| native | tooltip.sweep.initial | busy | first_visible_change | ms | 5.505, -0.1542 | 2.676 |
| native | tooltip.sweep.initial | small | first_visible_change | ms | 37.73, 4.724 | 21.23 |
| native | tooltip.sweep.reference | busy | first_visible_change | ms | 0.9444, -15.9 | -7.476 |
| native | tooltip.sweep.reference | small | first_visible_change | ms | 10.25, 5.259 | 7.757 |
| native | tooltip.sweep.replacement | busy | expected_content | ms | 38.86, 36.64 | 37.75 |
| native | tooltip.sweep.replacement | busy | first_visible_change | ms | 25.17, 57.41 | 41.29 |
| native | tooltip.sweep.replacement | small | expected_content | ms | 0.4728, 10.75 | 5.613 |
| native | tooltip.sweep.replacement | small | first_visible_change | ms | 9.158, -7.524 | 0.817 |
| native | window.launch | busy | window_state | ms | 22.04, -5.532 | 8.253 |
| native | window.launch | small | window_state | ms | -34.12, 21.91 | -6.107 |
| native | window.minimize | busy | window_state | ms | 0.1157, 2.916 | 1.516 |
| native | window.minimize | small | window_state | ms | 3.687, 0.05266 | 1.87 |
| native | window.restore | busy | window_state | ms | -7.611, 0.875 | -3.368 |
| native | window.restore | small | window_state | ms | -10.44, 3.751 | -3.343 |
| native | window_preview.1_windows | small | captured_thumbnail | ms | -0.8809, 7.767 | 3.443 |
| native | window_preview.1_windows | small | first_visible_change | ms | -0.8809, 7.767 | 3.443 |
| native | window_preview.2_windows | busy | captured_thumbnail | ms | 3.831, 27.77 | 15.8 |
| native | window_preview.2_windows | busy | first_visible_change | ms | 3.831, 27.77 | 15.8 |
| native | window_preview.build | busy | gtk_cards | ms | 0.6557, -13.6 | -6.472 |
| native | window_preview.build | small | gtk_cards | ms | 1.88, 5.045 | 3.462 |
| native | window_preview.fallback | busy | gtk_cards | ms | 0.1412, -0.1106 | 0.01528 |
| native | window_preview.fallback | small | gtk_cards | ms | 1.703, 3.101 | 2.402 |
| native | window_preview.reopen | busy | gtk_cards | ms | 1.275, -1.703 | -0.214 |
| native | window_preview.reopen | small | gtk_cards | ms | 1.912, -0.4835 | 0.7144 |
| native | window_preview.update | busy | gtk_cards | ms | 1.973, -1.787 | 0.09292 |
| native | window_preview.update | small | gtk_cards | ms | 0.7493, 0.4332 | 0.5913 |
