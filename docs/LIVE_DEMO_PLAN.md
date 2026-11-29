# Live Docking on the website

The demo sits between the hero recording and the feature row. It shows the
Overview shelf as a still while a supported browser starts the real Docking
process. Docking's X11 output replaces the still in place when its X11 shelf is mapped, Docking answers
a D-Bus request, and the display connection is ready. Reset stops the old guest and reopens the
same read-only image with fresh in-memory writes.

1. Share the Overview pin order with the guest builder. Seed the folder stack,
   preferences, and representative guest windows. Keep the same icons and
   use clearly named demo launchers for apps that are impractical to ship.
2. Build a version-pinned ARM64 Debian image with the Docking release, GTK,
   an X11 desktop, and the SVG loaders. Serve the image separately as an
   immutable static asset with HTTP byte ranges.
3. Start Unkernel near the viewport on browsers with JSPI. Forward the
   guest-local X11 display over vsock to noVNC. Keep the preview and tour link
   available during startup and on failure. Give visitors who enable reduced
   data usage a manual start control.
4. Test the four website locales and verify the actual X11 shelf, Clock,
   pointer interaction, and reset with the built image. Record the time to
   interaction and the bytes loaded on a cold visit.

The prepared guest supports a cold boot and a snapshot of the mapped shelf.
The snapshot removes the cost of starting Python, GTK and the applets on every
visit. Its restore path checks the image identity and generation before
adapting the HTTP storage stamp. A cold Chromium run first painted the full shelf in
108–141 seconds and fetched 164 MiB in image ranges on loopback. The responsive
snapshot captures Docking after it reports all 29 pins. The integrated Chromium
test took 19 seconds with a 92 MiB snapshot and 10 MiB of image ranges, and
verified pointer hover, keyboard exit, and reset. [Unkernel SDK](https://github.com/pithings/unkernel)
