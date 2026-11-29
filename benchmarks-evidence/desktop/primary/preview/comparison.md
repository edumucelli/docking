# Paired benchmark experiment

Host **primary**, topic **popups**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `46116bfad5c24614e8bab0935ec0fd0b02d6e5c3`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | applet_stack.first_open | busy | gtk_selectable_entry_drawn | ms | 1.228, -1.459 | -0.1153 |
| native | applet_stack.first_open | small | gtk_selectable_entry_drawn | ms | -0.2146, -2.936 | -1.575 |
| native | applet_stack.prewarm | busy | gtk_layout | ms | -0.4777, 0.01263 | -0.2326 |
| native | applet_stack.prewarm | small | gtk_layout | ms | 0.1088, 0.000819 | 0.0548 |
| native | applet_stack.prewarmed_open | busy | gtk_selectable_entry_drawn | ms | -6.561, 6.423 | -0.0691 |
| native | applet_stack.prewarmed_open | small | gtk_selectable_entry_drawn | ms | -0.6252, 0.4293 | -0.09795 |
| native | applet_stack.refresh | busy | gtk_reconcile | ms | -0.0971, -0.1247 | -0.1109 |
| native | applet_stack.refresh | small | gtk_reconcile | ms | 0.6612, 0.8337 | 0.7474 |
| native | applet_stack.repeat_open | busy | gtk_selectable_entry_drawn | ms | -1.456, -1.055 | -1.255 |
| native | applet_stack.repeat_open | small | gtk_selectable_entry_drawn | ms | 0.0171, 1.021 | 0.5189 |
| native | applet_stack.scroll | busy | gtk_scrolled_draw | ms | -0.03787, 8.969 | 4.466 |
| native | folder_stack.first_open | busy | first_visible_change | ms | -1.589, 10.67 | 4.542 |
| native | folder_stack.first_open | busy | visible_thumbnail | ms | -1.589, 10.67 | 4.542 |
| native | folder_stack.first_open | small | first_visible_change | ms | 40.86, -6.165 | 17.35 |
| native | folder_stack.first_open | small | visible_thumbnail | ms | 40.86, -6.165 | 17.35 |
| native | folder_stack.repeat_open | busy | first_visible_change | ms | -21.7, 2.389 | -9.653 |
| native | folder_stack.repeat_open | busy | visible_thumbnail | ms | -21.7, 2.389 | -9.653 |
| native | folder_stack.repeat_open | small | first_visible_change | ms | 44.98, -0.6189 | 22.18 |
| native | folder_stack.repeat_open | small | visible_thumbnail | ms | 44.98, -0.6189 | 22.18 |
| native | menu.context | busy | first_visible_change | ms | -0.7571, -2.574 | -1.666 |
| native | menu.context | small | first_visible_change | ms | 3.509, -13.86 | -5.177 |
| native | tooltip.applet.open | busy | first_visible_change | ms | -4.533, 1.296 | -1.618 |
| native | tooltip.applet.open | small | first_visible_change | ms | 0.4287, 0.6294 | 0.529 |
| native | tooltip.launcher.open | busy | first_visible_change | ms | -3.974, 3.476 | -0.2493 |
| native | tooltip.launcher.open | small | first_visible_change | ms | 1.676, 0.3522 | 1.014 |
| native | tooltip.reposition | busy | gtk_moved | ms | -0.127, -0.01188 | -0.06944 |
| native | tooltip.reposition | small | gtk_moved | ms | 0.008632, 0.05383 | 0.03123 |
| native | tooltip.rich_applet.burst | busy | gtk_dispatch | ms | -0.9444, 0.08291 | -0.4308 |
| native | tooltip.rich_applet.burst | busy | gtk_last_tooltip_drawn | ms | -3.027, 0.2129 | -1.407 |
| native | tooltip.rich_applet.burst | busy | tooltip_builds | count | 0, 0 | 0 |
| native | tooltip.rich_applet.burst | small | gtk_dispatch | ms | 0.05797, -0.08031 | -0.01117 |
| native | tooltip.rich_applet.burst | small | gtk_last_tooltip_drawn | ms | 2.691, -0.1937 | 1.249 |
| native | tooltip.rich_applet.burst | small | tooltip_builds | count | 0, 0 | 0 |
| native | tooltip.rich_applet.open | busy | gtk_first_draw | ms | -1.882, 0.8637 | -0.5091 |
| native | tooltip.rich_applet.open | small | gtk_first_draw | ms | 5.69, 5.06 | 5.375 |
| native | tooltip.sweep.initial | busy | first_visible_change | ms | -0.8477, -0.3255 | -0.5866 |
| native | tooltip.sweep.initial | small | first_visible_change | ms | 2.154, 0.3362 | 1.245 |
| native | tooltip.sweep.reference | busy | first_visible_change | ms | -1.296, -2.123 | -1.709 |
| native | tooltip.sweep.reference | small | first_visible_change | ms | -1.944, 3.599 | 0.8275 |
| native | tooltip.sweep.replacement | busy | expected_content | ms | -2.529, 2.966 | 0.2188 |
| native | tooltip.sweep.replacement | busy | first_visible_change | ms | -2.104, 23.37 | 10.63 |
| native | tooltip.sweep.replacement | small | expected_content | ms | -0.3376, 11.81 | 5.736 |
| native | tooltip.sweep.replacement | small | first_visible_change | ms | -2.37, 1.839 | -0.2655 |
| native | window.launch | busy | window_state | ms | 20.75, -55.92 | -17.58 |
| native | window.launch | small | window_state | ms | 45.14, -21.79 | 11.67 |
| native | window.minimize | busy | window_state | ms | -0.0574, 0.1097 | 0.02614 |
| native | window.minimize | small | window_state | ms | 0.1761, 0.1998 | 0.188 |
| native | window.restore | busy | window_state | ms | 0.1922, 4.867 | 2.53 |
| native | window.restore | small | window_state | ms | 5.658, 0.9894 | 3.323 |
| native | window_preview.1_windows | small | captured_thumbnail | ms | 6.113, -3.496 | 1.309 |
| native | window_preview.1_windows | small | first_visible_change | ms | 6.113, -3.496 | 1.309 |
| native | window_preview.2_windows | busy | captured_thumbnail | ms | -25.55, -7.373 | -16.46 |
| native | window_preview.2_windows | busy | first_visible_change | ms | -25.55, -7.373 | -16.46 |
| native | window_preview.build | busy | gtk_cards | ms | -3.442, 0.6667 | -1.388 |
| native | window_preview.build | small | gtk_cards | ms | -0.4409, 1.615 | 0.587 |
| native | window_preview.fallback | busy | gtk_cards | ms | -1.025, 2.433 | 0.7042 |
| native | window_preview.fallback | small | gtk_cards | ms | 1.239, 1.084 | 1.162 |
| native | window_preview.reopen | busy | gtk_cards | ms | -2.076, -2.184 | -2.13 |
| native | window_preview.reopen | small | gtk_cards | ms | -1.304, 1.204 | -0.05016 |
| native | window_preview.update | busy | gtk_cards | ms | -0.446, 1.715 | 0.6346 |
| native | window_preview.update | small | gtk_cards | ms | -1.51, 0.5904 | -0.4596 |
