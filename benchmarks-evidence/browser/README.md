# Browser preview baseline

The preview at `f2f6665b` ran in Chrome 158 with Playwright 1.65 on the
primary host. Each mode used three fresh browser contexts. Trial order
alternated between the two modes. The raw report records the exact checkout
and harness revisions, viewport, browser versions, and four guest asset hashes.

| Mode | First framebuffer, median and range | Hover pixel change, median and range | Reset framebuffer, median and range |
| --- | ---: | ---: | ---: |
| Native guest | 2.54 s (2.39–2.86 s) | 1,744 ms (19–1,771 ms) | 2.07 s (2.06–2.09 s) |
| Motion preview | 4.39 s (4.27–24.46 s) | 54 ms (22–435 ms) | 4.16 s (4.04–29.25 s) |

The first motion trial was a large outlier, and native guest hover varied
widely. Keep the raw observations available for comparisons and repeat the
baseline before setting a budget. The endpoints sample backing-canvas pixels
using Playwright and animation frames. All 18 website tests passed.

[Raw browser baseline](baseline/browser.json) ·
[Browser tooling PR #597](https://github.com/edumucelli/docking/pull/597)
