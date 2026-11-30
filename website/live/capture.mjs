import { execFile } from "node:child_process";
import { mkdtemp, readFile, rename, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { promisify } from "node:util";
import { fileURLToPath } from "node:url";
import { setTimeout as delay } from "node:timers/promises";
import { gzipSync } from "node:zlib";
import { createKernel, encodeSnapshot } from "unkernel/node";
import { imageName } from "./asset.mjs";

const args = process.argv.slice(2);
const motion = args[0] === "--motion";
const distro = args[Number(motion)] || fileURLToPath(new URL(`../../artifacts/live/${imageName}`, import.meta.url));
const output = distro + (motion ? ".motion.snapshot.gz" : ".snapshot.gz");
let script = await readFile(new URL("./session.sh", import.meta.url), "utf8");
const fileManager = motion && process.env.DOCKING_LIVE_PCMANFM;
const vm = await createKernel({ distro, memoryMiB: 768, ...(motion ? { cpus: 2, worker: true, shm: true } : {}) });
const timeout = setTimeout(() => vm.stop(), 240_000);

try {
  const setup = await vm.exec("sh", ["/usr/lib/docking-demo/prepare.sh"], { user: "root" });
  if (setup.exitCode !== 0) throw new Error(setup.stderr);

  if (motion) {
    const scratch = await mkdtemp(join(tmpdir(), "docking-drag-cursor-"));
    let cursor;
    try {
      const compiler = process.arch === "arm64" ? "cc" : "aarch64-linux-gnu-gcc";
      const source = fileURLToPath(new URL("./guest-motion/drag-cursor.c", import.meta.url));
      const library = join(scratch, "drag-cursor.so");
      // GTK resolves XInput and XFixes through the guest's dynamic loader.
      await promisify(execFile)(compiler, [
        "-O2", "-ffreestanding", "-nostdlib", "-shared", "-fPIC", "-Wl,-s", source, "-o", library,
      ]);
      cursor = await readFile(library);
    } finally {
      await rm(scratch, { recursive: true, force: true });
    }
    const copiedCursor = await vm.exec("sh", ["-ec", "base64 -d > /tmp/docking-drag-cursor.so"], {
      user: "root", input: cursor.toString("base64"),
    });
    if (copiedCursor.exitCode) throw new Error(copiedCursor.stderr);
    const preload = 'LD_PRELOAD="$docking_preload" docking';
    if (!script.includes(preload)) throw new Error("The drag cursor needs Docking's session preload.");
    script = script.replace(preload, 'LD_PRELOAD="$docking_preload:/tmp/docking-drag-cursor.so" docking');

    const target = "/usr/lib/docking/python/docking/ui";
    for (const [source, name] of [
      ["paint.py", "browser_paint.py"],
      ["coverage.py", "browser_paint_coverage.py"],
      ["calendar.py", "browser_calendar.py"],
      ["drag_cursor.py", "browser_drag_cursor.py"],
    ]) {
      const input = await readFile(new URL(`./guest-motion/${source}`, import.meta.url), "utf8");
      const copied = await vm.exec("sh", ["-ec", 'cat > "$1"', "sh", `${target}/${name}`], { user: "root", input });
      if (copied.exitCode) throw new Error(copied.stderr);
    }
    const popupSources = Object.fromEntries(await Promise.all(["applets/popup.py", "applets/calendar/applet.py"].map(async (file) => [
      file, await readFile(new URL(`../../docking/${file}`, import.meta.url), "utf8"),
    ])));
    const copied = await vm.exec("sh", ["-ec", "cat > /tmp/docking-popup-sources.json"], {
      user: "root", input: JSON.stringify(popupSources),
    });
    if (copied.exitCode) throw new Error(copied.stderr);
    const input = await readFile(new URL("./guest-motion/install.py", import.meta.url), "utf8");
    const installed = await vm.exec("python3", ["-"], { user: "root", input });
    if (installed.exitCode) throw new Error(installed.stderr);
  }

  if (fileManager) {
    const binary = await readFile(fileManager);
    const copied = await vm.exec("sh", ["-ec", "mkdir -p /tmp/docking-file-manager; base64 -d > /tmp/docking-file-manager/pcmanfm; chmod 755 /tmp/docking-file-manager/pcmanfm"], {
      user: "root", input: binary.toString("base64"),
    });
    if (copied.exitCode) throw new Error(copied.stderr);
    const hook = await readFile(new URL("./guest-motion/file-manager.py", import.meta.url), "utf8");
    const installed = await vm.exec("python3", ["-"], { user: "root", input: hook });
    if (installed.exitCode) throw new Error(installed.stderr);
  }

  // The browser must be able to attach to X11 after the capture closes its CLI.
  const launch = await vm.exec("sh", ["-c", `
    export DOCKING_DEMO_FRAME_RATE=${motion ? 90 : 30}
    ${fileManager ? "export DOCKING_DEMO_PREPARE_FILE_WINDOW=1" : ""}
    export DOCKING_DEMO_GDK_RENDERING=${motion ? "image" : "similar"}
    cat > /tmp/docking-session.sh
    setsid dbus-run-session -- sh /tmp/docking-session.sh \
      < /dev/null > /tmp/docking-session.log 2>&1 &
  `], { input: script });
  if (launch.exitCode !== 0) throw new Error(launch.stderr);

  while (true) {
    let marker = "grep -q DOCKING_DEMO_READY /tmp/docking-session.log";
    if (fileManager) marker += " && grep -q DOCKING_DEMO_FILE_MANAGER_READY /tmp/docking-session.log";
    const state = await vm.exec("sh", ["-c", motion ? marker + " && test -s /tmp/docking-geometry-grid.stats" : marker]);
    if (state.exitCode === 0) break;
    await delay(800);
  }

  let poses;
  if (motion) {
    const exported = await vm.exec("base64", ["/tmp/docking-poses.f32"]);
    if (exported.exitCode) throw new Error(exported.stderr);
    poses = Buffer.from(exported.stdout, "base64");
    if (poses.length !== 960 * (6 + 11 * 3) * Float32Array.BYTES_PER_ELEMENT) {
      throw new Error(`Unexpected native dock pose table size ${poses.length}`);
    }
  }
  const snapshot = await vm.snapshot({ stop: true, dropCaches: true });
  const compressed = gzipSync(encodeSnapshot(snapshot), { level: 8 });
  const pending = output + `.${process.pid}.tmp`;
  await writeFile(pending, compressed);
  if (poses) {
    const table = distro + ".motion.f32";
    const pendingTable = table + `.${process.pid}.tmp`;
    await writeFile(pendingTable, poses);
    await rename(pendingTable, table);
  }
  await rename(pending, output);
  console.log(`Saved ${output} (${Math.round(compressed.length / 1048576)} MiB)`);
} finally {
  clearTimeout(timeout);
  vm.stop();
}
