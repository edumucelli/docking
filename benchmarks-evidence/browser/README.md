# Browser preview baseline

The preview at `f2f6665b` ran in Chrome 158 with Playwright 1.65 on the
primary host. Two independent runs used three fresh browser contexts per mode
and alternated trial order. The raw reports pin both harness revisions and
record the viewport, browser versions, and four matching guest asset hashes.

| Run and mode | First framebuffer, median and range | Hover pixel change, median and range | Reset framebuffer, median and range |
| --- | ---: | ---: | ---: |
| Initial, native guest | 2.54 s (2.39–2.86 s) | 1,744 ms (19–1,771 ms) | 2.07 s (2.06–2.09 s) |
| Repeat, native guest | 2.32 s (2.24–2.33 s) | 1,701 ms (74–1,817 ms) | 2.08 s (2.02–2.39 s) |
| Initial, motion preview | 4.39 s (4.27–24.46 s) | 54 ms (22–435 ms) | 4.16 s (4.04–29.25 s) |
| Repeat, motion preview | 4.41 s (4.34–4.43 s) | 53 ms (3–104 ms) | 3.89 s (3.89–4.15 s) |

The initial motion trial took 24.46 s to reach its first framebuffer. The
slowest repeat motion trial took 4.43 s. Native guest hover varied widely in
both runs. These are advisory observations. The endpoints sample backing-canvas
pixels using Playwright and animation frames. All 18 website tests passed.

[Raw browser baseline](baseline/browser.json) · [Raw browser repeat](repeat/browser.json) ·
[Browser tooling PR #597](https://github.com/edumucelli/docking/pull/597)
