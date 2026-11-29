# Paired benchmark experiment

Host **secondary**, topic **popups**. Baseline `013d1fc891a4bb91990a082c8df11b62caa80177` and candidate `e40382a39eca59d8fab8e6da4994f8ecfa5df271`.

Within each pair, the delta is candidate minus baseline. Component values are run means. Native values are run medians.

| Suite | Workload | Profile | Metric | Unit | Pair deltas | Median delta |
| --- | --- | --- | --- | --- | --- | ---: |
| native | applet_stack.first_open | busy | gtk_selectable_entry_drawn | ms | 6.479, 7.489, -1.906 | 6.479 |
| native | applet_stack.first_open | small | gtk_selectable_entry_drawn | ms | -5.624, -8.365, 0.5126 | -5.624 |
| native | applet_stack.prewarm | busy | gtk_layout | ms | 0.1279, 0.1596, -0.03057 | 0.1279 |
| native | applet_stack.prewarm | small | gtk_layout | ms | 0.6654, 0.04531, -0.1221 | 0.04531 |
| native | applet_stack.prewarmed_open | busy | gtk_selectable_entry_drawn | ms | -0.2182, 3.164, 1.007 | 1.007 |
| native | applet_stack.prewarmed_open | small | gtk_selectable_entry_drawn | ms | 3.474, -0.3152, -6.898 | -0.3152 |
| native | applet_stack.refresh | busy | gtk_reconcile | ms | 0.8388, 0.9485, 0.933 | 0.933 |
| native | applet_stack.refresh | small | gtk_reconcile | ms | 1.49, 0.4112, -3.019 | 0.4112 |
| native | applet_stack.repeat_open | busy | gtk_selectable_entry_drawn | ms | 5.4, 1.348, 0.9618 | 1.348 |
| native | applet_stack.repeat_open | small | gtk_selectable_entry_drawn | ms | 0.6785, -0.4379, 1.021 | 0.6785 |
| native | applet_stack.scroll | busy | gtk_scrolled_draw | ms | 0.6208, -0.2693, -5.351 | -0.2693 |
| native | folder_stack.first_open | busy | first_visible_change | ms | 9.103, 18.12, 2.781 | 9.103 |
| native | folder_stack.first_open | busy | visible_thumbnail | ms | 9.103, 18.12, 2.781 | 9.103 |
| native | folder_stack.first_open | small | first_visible_change | ms | 0.2682, 1.897, 6.947 | 1.897 |
| native | folder_stack.first_open | small | visible_thumbnail | ms | 0.2682, 1.897, 6.947 | 1.897 |
| native | folder_stack.repeat_open | busy | first_visible_change | ms | 19.98, 3.949, 13.46 | 13.46 |
| native | folder_stack.repeat_open | busy | visible_thumbnail | ms | 19.98, 3.949, 13.46 | 13.46 |
| native | folder_stack.repeat_open | small | first_visible_change | ms | 3.894, -3.891, 0.8169 | 0.8169 |
| native | folder_stack.repeat_open | small | visible_thumbnail | ms | 3.894, -3.891, 0.8169 | 0.8169 |
| native | menu.context | busy | first_visible_change | ms | -23.58, -1.226, -1.804 | -1.804 |
| native | menu.context | small | first_visible_change | ms | -2.027, -65.45, -31.21 | -31.21 |
| native | tooltip.applet.open | busy | first_visible_change | ms | 4.195, -0.03837, 1.006 | 1.006 |
| native | tooltip.applet.open | small | first_visible_change | ms | -0.02473, -8.511, -1.421 | -1.421 |
| native | tooltip.launcher.open | busy | first_visible_change | ms | 3.448, -0.8026, -0.8832 | -0.8026 |
| native | tooltip.launcher.open | small | first_visible_change | ms | 0.5946, 1.785, 5.584 | 1.785 |
| native | tooltip.reposition | busy | gtk_moved | ms | 0.1089, 0.05613, -0.06391 | 0.05613 |
| native | tooltip.reposition | small | gtk_moved | ms | 0.3044, 0.0613, -0.02343 | 0.0613 |
| native | tooltip.rich_applet.burst | busy | gtk_dispatch | ms | -1.924, -0.7784, -1.133 | -1.133 |
| native | tooltip.rich_applet.burst | busy | gtk_last_tooltip_drawn | ms | -5.106, -0.3559, -3.458 | -3.458 |
| native | tooltip.rich_applet.burst | busy | tooltip_builds | count | -7, -7, -7 | -7 |
| native | tooltip.rich_applet.burst | small | gtk_dispatch | ms | -0.03941, -0.3669, -0.2216 | -0.2216 |
| native | tooltip.rich_applet.burst | small | gtk_last_tooltip_drawn | ms | 2.47, -2.06, 0.09371 | 0.09371 |
| native | tooltip.rich_applet.burst | small | tooltip_builds | count | -2, -2, -2 | -2 |
| native | tooltip.rich_applet.open | busy | gtk_first_draw | ms | -4.311, -0.1692, -1.764 | -1.764 |
| native | tooltip.rich_applet.open | small | gtk_first_draw | ms | 6.044, -7.402, -2.124 | -2.124 |
| native | tooltip.sweep.initial | busy | first_visible_change | ms | 4.507, -16.15, 2.452 | 2.452 |
| native | tooltip.sweep.initial | small | first_visible_change | ms | -6.254, -1.4, -33.37 | -6.254 |
| native | tooltip.sweep.reference | busy | first_visible_change | ms | 6.814, -5.905, 64.2 | 6.814 |
| native | tooltip.sweep.reference | small | first_visible_change | ms | 4.813, -2.157, 7.262 | 4.813 |
| native | tooltip.sweep.replacement | busy | expected_content | ms | -17.62, -40.24, 18.53 | -17.62 |
| native | tooltip.sweep.replacement | busy | first_visible_change | ms | 0.3381, -14.16, 2.653 | 0.3381 |
| native | tooltip.sweep.replacement | small | expected_content | ms | 23.85, 17.36, -18.81 | 17.36 |
| native | tooltip.sweep.replacement | small | first_visible_change | ms | 3.455, -1.783, -0.5555 | -0.5555 |
| native | window.launch | busy | window_state | ms | -35.56, -4.225, -45.18 | -35.56 |
| native | window.launch | small | window_state | ms | 18.43, 12.36, -95.85 | 12.36 |
| native | window.minimize | busy | window_state | ms | -1.423, 0.01551, -6.415 | -1.423 |
| native | window.minimize | small | window_state | ms | 0.05305, 0.1798, -0.163 | 0.05305 |
| native | window.restore | busy | window_state | ms | 10.09, 6.126, 34.02 | 10.09 |
| native | window.restore | small | window_state | ms | -7.663, 0.05805, 0.9356 | 0.05805 |
| native | window_preview.1_windows | small | captured_thumbnail | ms | 2.664, 18.26, -4.754 | 2.664 |
| native | window_preview.1_windows | small | first_visible_change | ms | 2.664, 18.26, -4.754 | 2.664 |
| native | window_preview.2_windows | busy | captured_thumbnail | ms | -4.739, 9.289, -26.16 | -4.739 |
| native | window_preview.2_windows | busy | first_visible_change | ms | -4.739, 9.289, -26.16 | -4.739 |
| native | window_preview.build | busy | gtk_cards | ms | -0.8963, -4.045, 0.114 | -0.8963 |
| native | window_preview.build | small | gtk_cards | ms | 5.474, -6.411, -6.839 | -6.411 |
| native | window_preview.fallback | busy | gtk_cards | ms | -0.3893, 0.4168, -2.15 | -0.3893 |
| native | window_preview.fallback | small | gtk_cards | ms | 0.3835, 0.1408, -8.281 | 0.1408 |
| native | window_preview.reopen | busy | gtk_cards | ms | -1.777, -0.5072, -3.815 | -1.777 |
| native | window_preview.reopen | small | gtk_cards | ms | 1.459, -0.6322, -0.9025 | -0.6322 |
| native | window_preview.update | busy | gtk_cards | ms | -0.05171, 0.4834, -2.259 | -0.05171 |
| native | window_preview.update | small | gtk_cards | ms | 1.771, -0.4789, -2.406 | -0.4789 |
