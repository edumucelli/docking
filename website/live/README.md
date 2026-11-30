# Build and serve the live Docking demo

For packaged guest files and performance measurements, see the
[live preview handoff](../../docs/LIVE_DEMO_HANDOFF.md).

Use a Debian 13 build host with `apt`, `curl`, `patch`, `debian-archive-keyring`,
`dpkg-deb`, `erofs-utils` 1.8 or later, `libglib2.0-bin`,
`shared-mime-info`, Python 3.13, Node.js 24, `libx11-dev`, `libxext-dev`,
`libxcomposite-dev`, `libxdamage-dev`, `libxfixes-dev`, and `libxrender-dev`.
Use `gcc` on ARM64 or `gcc-aarch64-linux-gnu` and `libc6-dev-arm64-cross` on
x86-64. The builder verifies the pinned Unkernel base image, Docking ARM64
package and xcompmgr source against SHA-256 digests. It resolves the runtime
packages using Debian's signed archive and extracts them into a separate guest
root. It never installs guest packages on the build host.

From the root of the repository:

```sh
npm --prefix website ci
website/live/build-image.sh
npm --prefix website run snapshot:live
npm --prefix website run snapshot:live -- --motion
npm --prefix website run dev
```

Open `http://127.0.0.1:8000/#try-docking`. Build output lives at
`artifacts/live/docking-2.35.0-aarch64-compact-r95.erofs`. The site build copies
that file into `website/dist/live` if present. The snapshot command captures a ready
demo from that same image and produces a `.snapshot.gz` sidecar. Rebuild the
sidecar after changing the guest image, session, or Unkernel version. Keep the
already-gzipped sidecar as a raw asset when serving it over HTTP. When
building for deployment, use
`DOCKING_LIVE_DEMO_IMAGE=/absolute/path/to/the/guest.erofs` during the site
build to use an image built elsewhere. The build picks up the adjacent
sidecar automatically. Use `DOCKING_LIVE_DEMO_SNAPSHOT` to name it explicitly.
Give a rebuilt image a new URL before publishing it with long-lived caching.

The `--motion` capture produces `.motion.snapshot.gz` and `.motion.f32`
sidecars next to the same image. It captures a two-CPU guest and exports
the starter shelf's native hover positions. The site build bundles the
two sidecars together. Use `Cross-Origin-Opener-Policy: same-origin` and
`Cross-Origin-Embedder-Policy: require-corp` on the site to enable the
shared-memory runtime. The local server supplies these headers. Visitors
with reduced motion, missing sidecars, or a host without cross-origin
isolation use the desktop snapshot or a fresh guest.
The image builder checks the guest's exact GDK binary before including the
X11 pointer-grab optimization used by the accelerated snapshot.
The motion capture builds the ARM64 drag cursor helper from its C source.

On a Debian 13 ARM64 build host, fetch PCManFM `1.4.0-1` with
`apt source pcmanfm=1.4.0-1` and install its Debian build dependencies.
Apply `website/live/pcmanfm-prepare-window.patch` with `patch -p1`
from the extracted PCManFM source, then build with
`dpkg-buildpackage -b -us -uc`. Extract the resulting ARM64 PCManFM
package and set `DOCKING_LIVE_PCMANFM` to its `usr/bin/pcmanfm` when
running the motion snapshot command. The capture starts the native
process and waits for the first hidden Tour files tab to load. The
tab uses PCManFM's ordinary folder monitor. Other folders continue
through PCManFM's normal open path. The Tour files pin uses the
resident process, with normal GIO
launching available if the process exits. The Longitude handoff
archive includes the exact source, executable, and cross-build inputs.

The production host must return HTTP 206 for byte ranges on the image and
serve the JavaScript modules and WebAssembly with their standard MIME types.
For example, a one-byte image probe should return a single byte and an accurate
`Content-Range` header:

```sh
curl --range 0-0 --dump-header - --output /dev/null \
  https://docking.cc/live/docking-2.35.0-aarch64-compact-r95.erofs
```

Run `npm --prefix website run test:live` after building the image and installing
Chromium with Playwright. The test boots the actual website panel and saves an
example under `artifacts/live`.

The site build works without the guest artifact. In that case the preview and
tour still work. The demo uses the usual website deployment, with an added
static image. Selecting **Live demo** starts the guest. Switching back to **GIF**
stops it and discards that session, as does **Reset** before it starts a fresh
guest. TigerVNC is the guest's 960×540 X11 server and listens on guest loopback
port 5900. The desktop uses XRender with GLX and DRI3 disabled, keeping Mesa's
software OpenGL renderer out of the ready snapshot. The browser's noVNC client
uses Unkernel's virtual socket to reach that port and draws the RFB updates
into the preview canvas. With the motion snapshot, an additional virtual
socket carries Docking's shelf artwork, icon positions, and fallback popup
bounds. The browser follows the pointer with Docking's exported positions.
The accelerated compositor sends covering-window geometry in the same VNC
update as the desktop pixels. noVNC applies that geometry to the shelf on
the framebuffer flip and hides the private pixels in the visible canvas.
During internal pin drags, the browser confirms that frame coverage is
available so the guest can defer duplicate X11 reads. A loss of frame
coverage triggers a fresh fallback mask while the drag remains active.
The accelerated preview gives Hextile priority for native window updates.
The HTTP server
only serves static assets. The guest starts without external networking or
access to the visitor's files.

The Desktop, Terminal, and Files launchers operate on the guest.
The Tour files pin opens directly in PCManFM. Left-click Screenshot to
capture the guest desktop. Open Tour files → Pictures and double-click
the saved PNG to view it inside the guest.
The reduced-motion preview draws the shelf inside the guest, so its
screenshots also include the shelf. Chrome,
Firefox, Sublime Text, and PyCharm keep their recognizable icons and open
labeled guest demo windows. Hardware and network-dependent applets can show
the guest's standard unavailable or offline state. WhatsApp and Telegram
initialize their embedded browsers on first click. The live shelf starts with
11 items from the Overview tour, in tour order. Ctrl+right-click the shelf to
open Docking’s menu and choose **Add Applet**. Unkernel and noVNC license notices
accompany their built assets.
