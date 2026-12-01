# Performance work

Keep the full benchmark suite as an advisory record across releases. Use a
focused experiment for each proposed runtime change. [Benchmark commands](../tools/benchmarks/README.md)

## From measurement to a pull request

1. **Pick an outcome.** Record the workload, fixture, measurement boundary and
   expected improvement. Choose a primary metric, a minimum worthwhile gain,
   and correctness or performance checks the change must preserve. Put these
   in the experiment record before looking at the candidate results.
2. **Measure the control.** Pin `upstream/master` and the harness revision.
   On each reference host, run several independent pairs against the same
   baseline revision. Keep each pair's delta to show the ordinary shift on
   that host. Match the workload, versions and fixture and run one experiment
   at a time on that machine. Include a second host for desktop-wide claims.
3. **Isolate one change.** Use a branch based on the pinned upstream commit
   with one optimization. Compare it with the same baseline and harness.
   Alternate baseline-first and candidate-first pairs to expose order effects.
   Check the distribution of pair differences and run more pairs when the
   effect is close to the control or the ordering matters. pyperf worker
   values characterize one run. Use the independent pairs to judge whether
   the change holds across runs.
4. **Decide from the evidence.** A change is ready for a PR when the gain is
   useful, repeats across the applicable hosts and run orders, exceeds the
   observed control variation, and preserves the agreed behavior and guard
   measurements. Confirm that conclusion with an uncertainty interval from
   independent pairs when the decision is close. A timing result is
   inconclusive when run-to-run variation, conflicting results, or missing
   observations leave the gain uncertain. Keep inconclusive or unfavorable
   experiments in the record and return to the workload later.
5. **Land and repeat.** Open a focused PR against `upstream/master` with the
   runtime change, relevant correctness tests, pinned revisions, and a short
   results table. Include the paired control and candidate results, the exact
   commands, and sanitized raw artifacts. Use Docking's ordinary review and
   CI before merging. Verify the push workflows on the actual `master` commit
   before landing the next performance PR. Recheck the improvement against the
   next upstream baseline and keep the experiment reference so it can be rerun.

Inspect a failed job's evidence before retrying it. When retrying the same
workflow for different `master` commits, let the first run and its dependent
jobs finish. GitHub Actions can cancel an active run on that branch when a
retry starts.

Run the affected desktop behavior checks for runtime changes involving
rendering or input. [Visual and native suites](../tests/visual/README.md)

## Topic rotation

| Topic | Next measurement or experiment |
| --- | --- |
| Hover and rendering | Compare the isolated hover slide change. Track first visible motion, update gaps during a continuous sweep, settling after the final input, and Cairo draw cost. Keep the stepped sweep for discrete moves. |
| Startup | Measure fresh-process first dock pixels and functional readiness. The first import profile identified eager Global Search imports as a startup cost. Test deferring that work with Search enabled and disabled, and measure first-query paint. |
| Idle | Calibrate visible and auto-hidden CPU, resident memory, and drawable damage, including a profile with applets removed. Use a longer observation window for recurring timers. |
| Popups and window actions | Use separate endpoints for tooltips, folder and applet stacks, context menus, and window preview thumbnails. Retain their behavior tests alongside timings. |
| Global Search | Recheck matching, provider result merging, and query-to-results paint before narrowing an optimization to one of those stages. |
| Application discovery and window tracking | Size the seeded catalog and replay the same window events for each pair. |
| Files and persistence | Keep the listing, recent-file filtering, and config load and save cases comparable by fixture and cache state. |
| Applets and tray | Use fixed sensor values and tray pixmaps, then check idle behavior of a running dock with applets enabled. |

## Experiment record

Copy this record for each hypothesis. Fill in the decision after reviewing the
raw samples and correctness checks.

```markdown
## Topic and hypothesis

- Workload and expected gain
- Primary metric, minimum worthwhile gain, and behavior and timing checks
- Baseline, candidate, and harness commits
- Fixtures, host labels, and reproduction commands
- Same-revision controls and candidate results per host
- Correctness checks and raw artifacts
- Decision and pull request link when applicable
```

The first hover experiment tested the renderer change from `perf/live-preview`
that bypasses extra slide animation during pointer-driven zoom. Its practical
target was one 60 Hz input interval of improvement in a hover response metric
or a repeatable 10% reduction in warm Cairo draw cost. Its guards were
continuous-motion gaps, settling, and dock layout and drag behavior. Four
pairs per host showed a smaller busy-profile motion gain and inconsistent
Cairo results, so the candidate stayed experimental.
