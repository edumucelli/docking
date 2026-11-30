# Desktop candidate experiments

All candidates start from `013d1fc8`. The same X11 harness runs on each
reference host. The first pass uses two A/A controls and alternating
candidate orders. Additional pairs are warranted when useful effects and
same-revision variation overlap or the ordering changes the conclusion.

| Area | Candidate | Primary outcome | Behavior and timing checks |
| --- | --- | --- | --- |
| Tooltips | Build the final rich tooltip in the scheduled idle callback | Busy dispatch at least 0.3 ms faster and one build for the burst | Latest item draws, transient menus and stacks still suppress tooltips |
| Stacks and files | Reuse the current sorted directory listing | At least 10% faster warm large directory listing | Folder stack thumbnails, sort changes, invalidation, and metadata enumeration |
| Window previews | Show the parent window after its cards are visible | At least 0.5 ms faster GTK card build in the busy fixture | Native thumbnails, layout, overflow, and fallback |
| Global Search | Stream token matching | At least 10% faster matching the larger catalog | Ranking, Unicode, first use and query-to-results paint |
| Catalog and window tracking | Avoid looking up absent Desktop Entry keys | At least 10% faster discovery of the larger catalog | Discovery diagnostics, initial preferences, and open/focus/close batches |
| Hover and rendering | Compute resting centers and zoom in one pass | At least 10% faster dense geometry sweep | Continuous update gaps, settling, and layout behavior |
| Applets and tray | Reuse the native Xlib binding for legacy tray lookups | At least 0.5 ms saved per repeated lookup | Same owner identity and tray burst behavior |
| Idle | Extend the visible and hidden observation windows | Compare 65-second windows with the prior short controls | CPU, RSS, visible pixel changes, and drawable damage |

These are experiment targets. Acceptance also requires gains to repeat across
the applicable hosts and orders, exceed control variation, and pass the guards.

## Popup results

The folder-stack entries below came from a click timer with hover-to-open
enabled. Hover could have opened the stack before timing started. Use the
corrected rerun for click-to-paint measurements. The component listing
results still describe the listing workload. [Corrected folder-stack baseline](../folder-stack-cycle/README.md)

| Workload | Primary median paired change | Secondary median paired change | Decision |
| --- | ---: | ---: | --- |
| Rich tooltip burst dispatch | −1.76 ms | −1.13 ms | [PR #592](https://github.com/edumucelli/docking/pull/592) |
| Warm folder stack thumbnail paint | −6.42 ms | +1.34 ms | No repeatable native paint gain. The same candidate also runs in the files experiment. |
| Busy preview card construction | −1.39 ms | −6.47 ms | Within observed controls. The secondary native thumbnail measurement also moved in the slower direction. |

The tooltip candidate cut eight widget builds to one on both hosts in all
six pairs. The largest same-revision dispatch shifts were 0.55 ms and
0.40 ms. The latest tooltip drew in all completed trials.

The final title-handling revision repeated that build reduction in two
pairs on each host against `6544fed7`. Median busy dispatch savings were
0.80 ms and 1.33 ms. The latest tooltip draw changed by +0.50 ms on
primary and −0.17 ms on secondary.

[Primary confirmation](../tooltip-release/primary/comparison.md) ·
[Secondary confirmation](../tooltip-release/secondary/comparison.md)

The local stored screenshots differed from the untouched checkout for
11 tooltip, stack and preview cases. All 11 corresponding candidate
and untouched renderings were pixel-identical in that environment. The
two selected hover and layout screenshots passed their stored comparisons.

One GitHub Actions GNOME X11 run reported missing pixels for a launcher
tooltip. The complete seven-case GNOME lane passed twice per revision in
alternating order on `6544fed7` and `c8b1a275` in the pinned CI container.
The hosted retry passed on the same candidate revision.
[Initial check](https://github.com/edumucelli/docking/actions/runs/46279698167/job/141401139649) ·
[Passing retry](https://github.com/edumucelli/docking/actions/runs/46279698167/job/141423684239)

[Primary popup control](primary/popup-control/comparison.md) ·
[Primary tooltip](primary/tooltip/comparison.md) ·
[Primary stacks](primary/stack/comparison.md) ·
[Primary previews](primary/preview/comparison.md)

[Secondary popup control](secondary/popup-control/comparison.md) ·
[Secondary tooltip](secondary/tooltip/comparison.md) ·
[Secondary stacks](secondary/stack/comparison.md) ·
[Secondary previews](secondary/preview/comparison.md)

## Global Search

Streaming token matching changed the large matching workload by a paired
median of −3.6% on primary and −6.3% on secondary. The same-revision
movements reached 16.5% and 37.6%. The first-use and query-to-paint
measurements also varied by run order. Keep the candidate experimental.

[Primary Search control](primary/search-control/comparison.md) ·
[Primary Search candidate](primary/search/comparison.md)

[Secondary Search control](secondary/search-control/comparison.md) ·
[Secondary Search candidate](secondary/search/comparison.md)

## Discovery and window tracking

Skipping absent Desktop Entry keys moved large-catalog discovery by a
paired median of −8.8% on primary and +3.3% on secondary, within
same-revision movements of 30.6% and 19.6%. Open, focus, and close batches
also varied within their controls. Keep the candidate experimental.
The registry behavior suite passed for the candidate.

[Primary catalog control](primary/catalog-control/comparison.md) ·
[Primary catalog candidate](primary/catalog/comparison.md)

[Secondary catalog control](secondary/catalog-control/comparison.md) ·
[Secondary catalog candidate](secondary/catalog/comparison.md)

## Files and persistence

Reusing the last sorted directory view improved the warm 256-entry listing
by a paired median of 44.8% on primary and 49.4% on secondary. It was faster
in all six paired runs. The median cold enumeration change was +0.15 ms and
+0.10 ms, respectively. Native stack paint varied within the controls.

The exact PR revision `ca2aa498` repeated the warm improvement against
`6544fed7`, with median savings of 46.0% on primary and 52.1% on secondary
across two further pairs per host. Cold enumeration moved by −0.1% and +0.1%.

[PR #595](https://github.com/edumucelli/docking/pull/595) ·
[Primary files control](primary/files-control/comparison.md) ·
[Primary files candidate](primary/files/comparison.md) ·
[Secondary files control](secondary/files-control/comparison.md) ·
[Secondary files candidate](secondary/files/comparison.md) ·
[Primary confirmation](../folder-release/primary/comparison.md) ·
[Secondary confirmation](../folder-release/secondary/comparison.md)

## Applets and tray

Reusing the successful Xlib binding saved a paired median of 4.23 ms on
primary and 5.41 ms on secondary per busy legacy tray-owner lookup. All
six pairs improved. The largest same-revision shifts were 3.62 and 0.41 ms.
System Monitor update and StatusNotifier icon-burst timings stayed within
their controls.

The final candidate preserves retries after a failed load. Against `6544fed7`
it saved 4.26 ms on primary and 5.25 ms on secondary across two confirmation
pairs per host. It passed 71 targeted tests.

[PR #596](https://github.com/edumucelli/docking/pull/596) ·
[Primary control](primary/applets-control/comparison.md) ·
[Secondary control](secondary/applets-control/comparison.md) ·
[Primary confirmation](../tray-release/primary/comparison.md) ·
[Secondary confirmation](../tray-release/secondary/comparison.md)

## Idle across a full minute

Both hosts completed 65-second visible, auto-hidden, and applet-free
windows in the small and busy profiles.

| Mode | Primary median CPU | Secondary median CPU | Primary / secondary drawable damage |
| --- | ---: | ---: | ---: |
| Visible | 1.92 ms/s | 1.92 ms/s | 0.046 / 0.031 events/s |
| Auto-hidden | 1.77 ms/s | 1.77 ms/s | 0.031 / 0.031 events/s |
| Without applets | 1.38 ms/s | 1.38 ms/s | 0 / 0 events/s |

The visible profiles had occasional pixel changes. The auto-hidden and
applet-free profiles recorded zero visible pixel changes. These are a
baseline for targeted timer changes. No idle runtime change was selected.

[Primary raw idle observations](primary/idle-minute/native.json) ·
[Secondary raw idle observations](secondary/idle-minute/native.json)

## Hover and rendering

The one-pass layout candidate changed the dense geometry sweep by a
paired median of −2.8% on primary and −12.3% on secondary. The secondary
same-revision shift reached 23.0%, and one candidate pair there was
slower. Continuous motion metrics also varied between hosts. Both
selected stored layout screenshots passed locally. Keep this candidate
experimental.

[Primary hover control](primary/hover-control/comparison.md) ·
[Primary hover candidate](primary/hover/comparison.md)

[Secondary hover control](secondary/hover-control/comparison.md) ·
[Secondary hover candidate](secondary/hover/comparison.md)
