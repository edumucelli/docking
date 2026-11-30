import { createKernel, decodeSnapshot, openDistroDisk } from "./unkernel/web.mjs";
import RFB from "./novnc/core/rfb.js";
import { createFrameCover } from "./frame-cover.mjs";
import { imageName, motionAvailable, motionSnapshotName, poseTableName, snapshotName } from "./asset.mjs";

const readyMarker = "DOCKING_DEMO_READY";
const guestImage = new URL(imageName, import.meta.url);

function waitForGuest(output, signal) {
  return new Promise((resolve, reject) => {
    const reader = output.getReader();
    const decoder = new TextDecoder();
    const cancel = () => void reader.cancel().catch(() => {});
    signal.addEventListener("abort", cancel, { once: true });
    void (async () => {
      let recent = "";
      let ready = false;
      try {
        while (!signal.aborted) {
          const { done, value } = await reader.read();
          if (done) break;
          if (ready) continue;
          recent = (recent + decoder.decode(value, { stream: true })).slice(-4096);
          if (recent.includes(readyMarker)) {
            ready = true;
            resolve();
          }
        }
        if (!ready) reject(signal.reason || new Error("Docking did not open its guest window.\n" + recent));
      } catch (error) {
        reject(error);
      } finally {
        signal.removeEventListener("abort", cancel);
        reader.releaseLock();
      }
    })();
  });
}

function vncChannel(connection) {
  const reader = connection.readable.getReader();
  const writer = connection.writable.getWriter();
  const channel = {
    binaryType: "arraybuffer",
    onclose: null,
    onerror: null,
    onmessage: null,
    onopen: null,
    protocol: "",
    readyState: "open",
    send(data) {
      void writer.write(data.slice()).catch((error) => channel.onerror?.(error));
    },
    close() {
      if (channel.readyState === "closed") return;
      channel.readyState = "closed";
      connection.close();
      queueMicrotask(() => channel.onclose?.({ code: 1000 }));
    },
  };
  void (async () => {
    try {
      while (channel.readyState === "open") {
        const { done, value } = await reader.read();
        if (done) break;
        const { buffer, byteOffset, byteLength } = value;
        const data = byteOffset === 0 && byteLength === buffer.byteLength
          ? buffer : buffer.slice(byteOffset, byteOffset + byteLength);
        channel.onmessage?.({ data });
      }
    } catch (error) {
      channel.onerror?.(error);
    } finally {
      channel.close();
      reader.releaseLock();
    }
  })();
  return channel;
}

async function resumeGuest(signal, lifetime, snapshotAsset = snapshotName) {
  if (!globalThis.DecompressionStream || (navigator.deviceMemory && navigator.deviceMemory < 4)) return;
  const response = await fetch(new URL(snapshotAsset, import.meta.url), { signal });
  if (!response.ok || !response.body) return;
  const inflated = response.body.pipeThrough(new DecompressionStream("gzip"));
  const snapshot = decodeSnapshot(new Uint8Array(await new Response(inflated).arrayBuffer()));
  signal.throwIfAborted();

  // The published image is the same EROFS filesystem as the capture. Its HTTP
  // stamp varies by host, so keep Unkernel's content and generation checks.
  const disk = await openDistroDisk(guestImage.href);
  const current = disk.snapshotState();
  disk.close();
  if (snapshot.disks.length !== 1 || snapshot.disks[0].identity !== current.identity ||
      snapshot.disks[0].gen !== current.gen) return;
  snapshot.disks[0].stamp = current.stamp;
  return createKernel({ distro: guestImage.href, restore: snapshot, worker: true, transferRestore: true,
    shm: snapshotAsset === motionSnapshotName, signal: lifetime });
}

export async function openDesktop(target, lifetime, disconnected) {
  const timeout = AbortSignal.timeout(240_000);
  const startup = AbortSignal.any([lifetime, timeout]);
  const probe = await fetch(guestImage, { headers: { Range: "bytes=0-0" }, signal: startup });
  await probe.body?.cancel();
  if (probe.status !== 206 || !/^bytes 0-0\/\d+$/.test(probe.headers.get("Content-Range") || "")) {
    throw new Error("The demo image is unavailable or the server does not support byte ranges.");
  }
  const snapshotError = (error) => {
    startup.throwIfAborted();
    console.warn("Docking demo snapshot:", error);
  };
  let poses, resumed;
  if (motionAvailable && globalThis.crossOriginIsolated && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    resumed = await (async () => {
      const response = await fetch(new URL(poseTableName, import.meta.url), { signal: startup });
      if (!response.ok) return;
      const data = await response.arrayBuffer();
      if (data.byteLength !== 960 * (6 + 11 * 3) * Float32Array.BYTES_PER_ELEMENT) return;
      poses = new Float32Array(data);
      return resumeGuest(startup, lifetime, motionSnapshotName);
    })().catch(snapshotError);
  }
  if (!resumed) {
    poses = null;
    resumed = await resumeGuest(startup, lifetime).catch(snapshotError);
  }
  const vm = resumed || await createKernel({ distro: guestImage.href, memoryMiB: 768, worker: true, signal: lifetime });
  let channel;
  let rfb;
  let stopped = false;
  const stop = () => {
    if (stopped) return;
    stopped = true;
    rfb?.disconnect();
    channel?.close();
    vm.stop();
  };
  lifetime.addEventListener("abort", stop, { once: true });
  timeout.addEventListener("abort", stop, { once: true });
  try {
    startup.throwIfAborted();
    if (!resumed) {
      const session = await fetch(new URL("./session.sh", import.meta.url), { signal: startup });
      if (!session.ok) throw new Error("The demo session could not be loaded.");
      const script = await session.text();
      const setup = await vm.exec("sh", ["/usr/lib/docking-demo/prepare.sh"], { user: "root" });
      if (setup.exitCode !== 0) throw new Error(setup.stderr);
      const guest = await vm.spawn("dbus-run-session", ["--", "sh", "-c", script]);
      await waitForGuest(guest.output, lifetime);
    }
    startup.throwIfAborted();
    const connection = await vm.connect(5900, { signal: startup });
    if (startup.aborted) {
      connection.close();
      startup.throwIfAborted();
    }
    channel = vncChannel(connection);
    const frameCover = poses ? createFrameCover() : null;
    rfb = new RFB(target, channel, { shared: false, preferHextile: Boolean(poses), frameCover });
    rfb.compressionLevel = 0;
    rfb.scaleViewport = true;
    rfb.showDotCursor = true;
    await new Promise((resolve, reject) => {
      rfb.addEventListener("connect", resolve, { once: true });
      rfb.addEventListener("disconnect", () => reject(new Error("Display disconnected while starting.")), { once: true });
      startup.addEventListener("abort", () => reject(startup.reason), { once: true });
    });
    rfb.addEventListener("disconnect", disconnected, { once: true });
    // The noVNC connection is ready before its first framebuffer update.
    const canvas = target.querySelector("canvas");
    const context = canvas.getContext("2d");
    while (true) {
      startup.throwIfAborted();
      if (canvas.width && canvas.height) {
        const pixel = context.getImageData(canvas.width / 4, canvas.height / 4, 1, 1).data;
        if (pixel[1] > 20) break;
      }
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    if (poses) {
      const shelfStartup = AbortSignal.any([startup, AbortSignal.timeout(12_000)]);
      const { openShelf } = await import("./shelf.mjs");
      await openShelf(vm, canvas, poses, lifetime, shelfStartup, frameCover, () => rfb._cursorImage).catch((error) => {
        startup.throwIfAborted();
        console.warn("Docking shelf renderer:", error);
      });
    }
  } catch (error) {
    stop();
    throw error;
  } finally {
    timeout.removeEventListener("abort", stop);
  }
}
