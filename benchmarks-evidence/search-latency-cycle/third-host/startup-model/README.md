# Third-host X11 startup and model construction

This uses the same pinned baseline, startup fixtures, model diagnostics
and source-before-precompiled order as the earlier experiment.

The busy, Search-enabled median launch to a usable dock was 1223.59 ms
across 24 launches. The four A/A usable-dock changes in
milliseconds were -13.67, -0.38, +1.25, -20.93. The largest absolute change was 20.93 ms.

The initial diagnostic median model construction was 166.08 ms.
Each detailed median below is across six busy, Search-enabled launches.

| Constructor stage | Source | Precompiled |
| --- | ---: | ---: |
| Model construction | 168.74 ms | 139.28 ms |
| Load pinned items | 168.64 ms | 139.20 ms |
| Applet catalog discovery | 18.86 ms | 12.54 ms |
| Decode a previously seen icon path and size | 11.21 ms | 11.24 ms |

The source and precompiled diagnostics ran in sequence. Their timings
show where each run spent time.

[Controls](control/comparison.md) · [Initial probe](profile-results/native.json) · [Source diagnostics](profile-detail/source/native.json) · [Precompiled diagnostics](profile-detail/precompiled/native.json)
