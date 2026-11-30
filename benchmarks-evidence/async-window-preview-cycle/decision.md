# Native asynchronous preview experiment

Record before running a candidate. The primary endpoint is the interval from
opening a popup over a cold capture cache to the first sampled compositor frame
containing all four requested window thumbnails. The improvement must be at
least 33 ms and exceed the largest absolute same-revision paired change on each
measured production-protocol host. The median for each order must pass, with
four independently started, alternating A/B pairs and three openings per arm.

Measure first-pixel and one-window latency, cache-ready to GTK image, GTK draw,
process CPU while holding the popup open, and capture starts as guards. Reject a
repeated latency regression larger than 33 ms and local control variation.
Capture starts must stay within the corresponding control range. Reject a
repeated CPU increase larger than both 0.5 percentage points of one core and the
local control spread. All requested markers must be absent before opening and
present in the output after opening. Closing must clear popup state and must
not start new capture requests. Check event delivery for a mismatching window or
size and for a closed or replaced popup in GTK tests.

Use the standard Wayland image-copy capture path for production evidence. The
private Phoc protocol is useful as a diagnostic, with a separate run group.
Treat screenshot times as upper bounds within the recorded sampling intervals.
