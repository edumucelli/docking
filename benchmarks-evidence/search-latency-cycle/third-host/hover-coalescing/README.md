# Third-host first hover motion with coalesced redraws

The third host followed the same Xvfb and Metacity procedure as the
earlier coalesced-redraw study. All four uninstrumented A/A pairs, eight
A/B pairs in two batches and eight instrumented draw pairs completed.

| Busy first-motion statistic | Third host |
| --- | ---: |
| Largest A/A difference | 9.91 ms |
| First four paired median changes | -13.39 ms |
| Confirmation paired median change | -12.58 ms |
| Combined paired median change | -12.58 ms |
| Approximate 95% paired bootstrap interval | -15.75 to -10.26 ms |
| Baseline-first median | -12.03 ms |
| Candidate-first median | -12.58 ms |

All eight pairs showed sooner first motion. The 12.58 ms median gain exceeded
the 9.91 ms control spread and appeared in both run orders. The gain fell short
of the original 16.7 ms practical target on this host.

| Timing guard | Paired median change | Largest A/A difference |
| --- | ---: | ---: |
| Busy longest gap while moving | -2.56 ms | 7.61 ms |
| Busy settle after input | +2.37 ms | 5.30 ms |
| Small first tracked motion | -18.03 ms | 6.07 ms |
| Busy GTK draw callbacks | -9.00 draws | 36.00 draws |
| Busy GTK callback wall time | +15.41 ms | 84.58 ms |

[Controls](control/comparison.md) · [First batch](candidate/comparison.md) · [Confirmation](confirmation/comparison.md) · [Instrumented controls](draw-control/comparison.md) · [Instrumented comparison](draw-candidate/comparison.md)
