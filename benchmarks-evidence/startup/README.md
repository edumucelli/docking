# Startup and first-use Search experiment

Global Search is initialized during startup, including in profiles where it is
disabled. The candidate defers its controller and dependent imports until the
feature is enabled. The primary outcome is first visible dock pixels with
Search disabled. Functional readiness is a second startup measurement.

The practical target is an 80 ms improvement in disabled startup. Evaluate the
paired effect and same-revision variation within each host and profile. The
enabled startup and first-use Search measurements check for transferred cost.
The existing startup and shortcut behavior must pass, including enabling
Search during a running session.

Run four same-revision pairs and four alternating A/B and B/A pairs on each
reference host. Pin the harness and Docking revisions. Use the normal X11
shortcut and recognize first query results from the seeded application icon.

## Results

The harness is `a13ad1e7`. The baseline is `013d1fc8` and the candidate
is `f88fea01`. Deltas are medians of the four candidate-minus-baseline
pairs. The primary's high-load run was restarted. One enabled-readiness
control trial timed out in the restart. The startup candidate runs and
the secondary controls completed.

| Outcome | Primary | Secondary |
| --- | ---: | ---: |
| Disabled first paint, small | −483 ms | −10 ms |
| Disabled first paint, busy | −715 ms | +34 ms |
| Enabled first paint, busy | −478 ms | +162 ms |
| First Search results, busy | +1 ms | +3 ms |

**Decision.** Keep the candidate experimental. The startup effect did not
replicate between hosts. Same-revision first paint also varied substantially,
and the primary improved in the enabled guard where the candidate still
creates the Search controller. The first-use probe is available for the
next startup experiment.

[Primary control](primary/control/comparison.md) ·
[Primary candidate](primary/candidate/comparison.md) ·
[Secondary control](secondary/control/comparison.md) ·
[Secondary candidate](secondary/candidate/comparison.md)
