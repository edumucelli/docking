import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { performance } from "node:perf_hooks";
import { chromium } from "playwright";
import { imageName } from "../live/asset.mjs";
import { websiteServer } from "../serve.mjs";

const server = websiteServer();
await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const origin = `http://127.0.0.1:${server.address().port}`;
let browser;
const expectedShelf = process.env.DOCKING_LIVE_EXPECT_SHELF;

try {
  const probe = await fetch(`${origin}/live/${imageName}`, { headers: { Range: "bytes=0-0" } });
  assert.equal(probe.status, 206, "Build the guest image before running this test.");
  assert.match(probe.headers.get("Content-Range"), /^bytes 0-0\/\d+$/);
  assert.equal((await probe.arrayBuffer()).byteLength, 1);
  browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, chromiumSandbox: true });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1020 },
    reducedMotion: expectedShelf === "native" ? "reduce" : "no-preference" });
  await context.addInitScript(() => {
    window.countShelfPixels = (canvas) => {
      const { width, height } = canvas;
      const overlay = document.querySelector("[data-browser-shelf]");
      let data;
      if (overlay) {
        const strip = new OffscreenCanvas(width, 8).getContext("2d", { willReadFrequently: true });
        strip.drawImage(canvas, 0, height - 10, width, 8, 0, 0, width, 8);
        strip.drawImage(overlay, 0, overlay.height - 10, width, 8, 0, 0, width, 8);
        ({ data } = strip.getImageData(0, 0, width, 8));
      } else {
        ({ data } = canvas.getContext("2d").getImageData(0, height - 10, width, 8));
      }
      let count = 0;
      for (let row = 0; row < 8; row += 2) {
        const wall = (row * width + 20) * 4;
        for (let x = Math.floor(width * 0.2); x < width * 0.8; x += 4) {
          const pixel = (row * width + x) * 4;
          const difference = Math.abs(data[pixel] - data[wall])
            + Math.abs(data[pixel + 1] - data[wall + 1])
            + Math.abs(data[pixel + 2] - data[wall + 2]);
          if (difference > 72) count++;
        }
      }
      return count;
    };
  });
  await context.route("**/*", (route) => route.request().url().startsWith(origin)
    ? route.continue() : route.abort());
  await context.route("**/live/desktop.mjs", async (route) => {
    const response = await route.fetch();
    const source = await response.text();
    const body = source.replace("  let channel;", "  window.testGuest = vm;\n  let channel;")
      .replace("    rfb.compressionLevel = 0;", `
        window.testDesktopEncodings = new Set();
        window.testFrameCover = frameCover;
        const handleRect = rfb._handleRect.bind(rfb);
        rfb._handleRect = (...args) => {
          const encoding = rfb._FBU.encoding;
          const handled = handleRect(...args);
          if (handled) window.testDesktopEncodings.add(encoding);
          return handled;
        };
        rfb.compressionLevel = 0;`);
    await route.fulfill({ response, body });
  });
  const page = await context.newPage();
  let imageBytes = 0;
  page.on("response", (response) => {
    if (response.url().endsWith(imageName) && response.status() === 206) {
      imageBytes += Number(response.headers()["content-length"]);
    }
  });
  page.on("pageerror", (error) => console.error(error));
  page.on("console", (message) => {
    if (message.type() === "warning" || message.type() === "error") console.log(message.text());
  });

  async function waitForDocking(section) {
    await page.waitForFunction(() => ["ready", "failed"].includes(
      document.querySelector("#try-docking").dataset.demoState,
    ), null, { timeout: 255_000 });
    assert.equal(await section.getAttribute("data-demo-state"), "ready");
    assert.equal(await section.locator("[data-demo-preview]").isVisible(), false);
    const canvas = section.locator("[data-demo-screen] canvas").first();
    assert.equal(await canvas.isVisible(), true);
    if (expectedShelf) {
      assert.equal(await section.locator("[data-browser-shelf]").count(), expectedShelf === "motion" ? 1 : 0);
    }
    const shelf = section.locator("[data-browser-shelf]");
    if (await shelf.count()) {
      const back = await canvas.boundingBox();
      const front = await shelf.boundingBox();
      assert.ok(front && front.height < back.height, "The shelf canvas should cover only the lower strip.");
      assert.ok(Math.abs(back.y + back.height - front.y - front.height) < 1,
        "The shelf canvas should line up with the bottom of the desktop.");
    }
    assert.deepEqual(await canvas.evaluate(({ width, height }) => [width, height]), [960, 540]);
    if (expectedShelf === "motion") {
      await page.waitForFunction(() => Array.isArray(window.testFrameCover?.rects), null, { timeout: 10_000 });
      assert.deepEqual(await canvas.evaluate(element => {
        const context = element.getContext("2d");
        return Array.from(context.getImageData(0, 0, 1, 2).data);
      }), await canvas.evaluate(element => {
        const row = element.getContext("2d").getImageData(0, 1, 1, 1).data;
        return [...row, ...row];
      }), "The private coverage row should be hidden in the visible canvas.");
    }
    await page.waitForFunction(() => {
      const canvas = document.querySelector("[data-demo-screen] canvas");
      const context = canvas.getContext("2d");
      const top = context.getImageData(200, 200, 1, 1).data;
      const bottom = context.getImageData(canvas.width * 0.02, canvas.height * 0.96, 1, 1).data;
      return top[1] > 50 && top[3] === 255 && bottom[1] > 50 && bottom[3] === 255;
    }, null, { timeout: 8000 });
    return canvas;
  }

  const started = performance.now();
  await page.goto(origin + "/#try-docking");
  const section = page.locator("#try-docking");
  const live = section.locator("[data-demo-start]");
  await live.click();
  const canvas = await waitForDocking(section);
  const readPins = () => page.evaluate(async () => {
    const result = await window.testGuest.exec("sh", ["-ec", `
      # The X server inherits the session address before any app starts.
      pid=$(pgrep -xo Xtigervnc)
      export DBUS_SESSION_BUS_ADDRESS=$(tr '\\000' '\\n' </proc/$pid/environ | sed -n 's/^DBUS_SESSION_BUS_ADDRESS=//p')
      dbus-send --session --print-reply --reply-timeout=20000 --dest=org.docking.Docking \
        /org/docking/Docking org.docking.Docking.Items1.ListPinnedIds
    `]);
    if (result.exitCode) throw new Error(result.stderr);
    return Array.from(result.stdout.matchAll(/string "([^"]+)"/g), (match) => match[1]);
  });
  const pins = await readPins();
  assert.equal(pins.length, 11);
  assert.ok(pins.includes("applet://clock"));
  assert.ok(pins.includes("applet://screenshot"));
  assert.ok(pins.includes("file:///home/user/Tour%20files"));
  assert.ok(!pins.includes("applet://volume"));
  console.log(`Initial readiness ${Math.round((performance.now() - started) / 1000)}s; ${Math.round(imageBytes / 1048576)} MiB in image ranges`);
  await mkdir("../artifacts/live", { recursive: true });
  await section.screenshot({ path: "../artifacts/live/docking-live.png" });

  await canvas.scrollIntoViewIfNeeded();
  const box = await canvas.boundingBox();
  const hero = await page.locator('img[src="/hero.gif"]').boundingBox();
  assert.ok(Math.abs(box.width - hero.width) <= 4, "The demo should match the tour width.");
  const hoverArea = {
    x: box.x + box.width * 0.25,
    y: box.y + box.height * 0.86,
    width: box.width * 0.10,
    height: box.height * 0.1,
  };
  const baseline = await page.screenshot({ clip: hoverArea });
  const shelfPixels = await canvas.evaluate((element) => {
    const initial = window.countShelfPixels(element);
    let minimum = initial;
    let frame;
    function sample() {
      minimum = Math.min(minimum, window.countShelfPixels(element));
      frame = requestAnimationFrame(sample);
    }
    frame = requestAnimationFrame(sample);
    window.stopShelfCheck = () => {
      cancelAnimationFrame(frame);
      return minimum;
    };
    return initial;
  });
  assert.ok(shelfPixels > 40, `The ready desktop should show the shelf (${shelfPixels} samples).`);
  await page.mouse.move(box.x + box.width * 0.296, box.y + box.height * 0.966);
  let changed = false;
  for (let attempt = 0; attempt < 10; attempt++) {
    await page.waitForTimeout(1200);
    changed = !baseline.equals(await page.screenshot({ clip: hoverArea }));
    if (changed) break;
  }
  assert.equal(changed, true, "The shelf should react to hover.");
  await section.screenshot({ path: "../artifacts/live/docking-live-hover.png" });
  for (let step = 1; step <= 32; step++) {
    const progress = 1 - Math.abs(step - 16) / 16;
    await page.mouse.move(box.x + box.width * (0.296 + progress * 0.40),
      box.y + box.height * 0.966);
    await page.waitForTimeout(55);
  }
  const minimumShelfPixels = await page.evaluate(() => window.stopShelfCheck());
  assert.ok(minimumShelfPixels >= shelfPixels / 2,
    `The shelf should stay visible during pointer motion (${minimumShelfPixels} of ${shelfPixels} samples).`);
  console.log("Verified shelf hover.");

  const waitForNativePopup = (type, mapped = true) => page.waitForFunction(async ([type, mapped]) => {
    const result = await window.testGuest.exec("sh", ["-ec", `
      export DISPLAY=:7
      for id in $(xwininfo -root -tree | awk '/"Docking":/ {print $1}'); do
        if xprop -id "$id" _NET_WM_WINDOW_TYPE | grep -q "_NET_WM_WINDOW_TYPE_$1" &&
            xwininfo -id "$id" | grep -q 'Map State: IsViewable'; then
          echo visible
          break
        fi
      done
    `, "dock-test", type]);
    return result.exitCode === 0 && (result.stdout.trim() === "visible") === mapped;
  }, [type, mapped], { polling: 200, timeout: 20_000 });
  const clockX = box.x + box.width * 0.567;
  const shelfY = box.y + box.height * 0.966;
  await page.mouse.move(clockX, shelfY);
  await waitForNativePopup("TOOLTIP");
  await page.mouse.click(clockX, shelfY, { button: "right" });
  await waitForNativePopup("POPUP_MENU");
  await waitForNativePopup("TOOLTIP", false);
  await page.keyboard.press("Escape");
  await waitForNativePopup("POPUP_MENU", false);
  await page.mouse.move(box.x + box.width * 0.20, box.y + box.height * 0.48);
  await page.mouse.move(clockX, shelfY);
  await waitForNativePopup("TOOLTIP");
  console.log("Verified native tooltips before and after the Clock context menu.");

  await page.mouse.click(box.x + box.width * 0.452, box.y + box.height * 0.966);
  await page.waitForFunction(async () => {
    const result = await window.testGuest.exec("env", ["DISPLAY=:7", "xwininfo", "-root", "-tree"]);
    return result.exitCode === 0 && /\bTour files\b[^\n]*"Pcmanfm"/i.test(result.stdout);
  }, null, { polling: 200, timeout: 20_000 });
  console.log("Verified that the Tour files pin opens the guest file manager.");

  await page.mouse.click(box.x + box.width * 0.529, box.y + box.height * 0.966);
  await page.waitForFunction(async () => {
    const result = await window.testGuest.exec("python3", ["-c", [
      "from pathlib import Path",
      "import gi",
      "gi.require_version('GdkPixbuf', '2.0')",
      "from gi.repository import GdkPixbuf",
      "path = next(Path('/home/user/Tour files/Pictures').glob('Screenshot_*.png'))",
      "image = GdkPixbuf.Pixbuf.new_from_file(str(path))",
      "assert (image.get_width(), image.get_height()) == (960, 540)",
    ].join("\n")]);
    return result.exitCode === 0;
  }, null, { polling: 200, timeout: 20_000 });
  console.log("Verified a real 960 × 540 guest PNG from the Screenshot applet.");
  const opened = await page.evaluate(() => window.testGuest.exec("sh", ["-ec", `
    export DISPLAY=:7 XDG_CONFIG_HOME="$HOME/.config" XDG_DATA_HOME="$HOME/.local/share"
    set -- "$HOME/Tour files/Pictures"/Screenshot_*.png
    gio open "$1"
  `], { user: "user" }));
  assert.equal(opened.exitCode, 0, opened.stderr);
  await page.waitForFunction(async () => {
    const result = await window.testGuest.exec("env", ["DISPLAY=:7", "xwininfo", "-root", "-tree"]);
    return result.exitCode === 0 && /"Screenshot_[^"\n]+\.png"/.test(result.stdout);
  }, null, { polling: 200, timeout: 20_000 });
  console.log("Verified that the PNG opens in the guest viewer.");
  await page.evaluate(() => window.testGuest.exec("pkill", [
    "-f", "^/usr/bin/python3 /usr/lib/docking-demo/desktop.py .*/Screenshot_",
  ]));
  await page.evaluate(() => window.testGuest.exec("pkill", ["-x", "pcmanfm"]));

  for (const visible of [true, false, true]) {
    await page.mouse.click(box.x + box.width * 0.567, box.y + box.height * 0.966);
    await page.waitForFunction(visible => {
      const canvas = document.querySelector("[data-demo-screen] canvas");
      const pixels = canvas.getContext("2d").getImageData(452, 365, 96, 48).data;
      let bright = 0;
      for (let i = 0; i < pixels.length; i += 4) {
        if (pixels[i] > 190 && pixels[i + 1] > 190 && pixels[i + 2] > 190) bright++;
      }
      return (bright > 60) === visible;
    }, visible, { timeout: 15_000 });
  }
  console.log("Verified the Clock applet opened, closed, and reopened its calendar.");
  if (expectedShelf) {
    const encoding = expectedShelf === "motion" ? 5 : 7;
    assert.ok(await page.evaluate(id => window.testDesktopEncodings.has(id), encoding),
      "The guest should send Hextile in motion mode and Tight in reduced-motion mode.");
  }

  await canvas.focus();
  await page.keyboard.press("Shift+Escape");
  const reset = section.locator("[data-demo-reset]");
  assert.equal(await reset.evaluate((button) => document.activeElement === button), true);
  await reset.click();
  await waitForDocking(section);
  await section.locator("[data-demo-gif]").click();
  assert.equal(await section.getAttribute("data-demo-state"), "idle");
  assert.equal(await canvas.count(), 0);
  await page.evaluate(() => Promise.race([
    window.testGuest.exited,
    new Promise((_, reject) => setTimeout(() => reject(new Error("Live guest did not exit")), 5000)),
  ]));
  await live.click();
  await waitForDocking(section);
  console.log("Verified eleven live pins, keyboard exit, reset, and switching between GIF and a fresh live guest.");

  const readSavedPins = async () => {
    const result = await window.testGuest.exec("cat", ["/home/user/.config/docking/dock.json"]);
    if (result.exitCode) throw new Error(result.stderr);
    const pins = JSON.parse(result.stdout).pinned;
    if (!pins.some(pin => pin?.target === "file:///home/user/Tour%20files" && pin.kind === "file")) {
      throw new Error("Tour files should stay a direct-open folder pin.");
    }
    return pins.map(pin => typeof pin === "string" ? pin : pin.target);
  };
  await canvas.scrollIntoViewIfNeeded();
  const fresh = await canvas.boundingBox();
  const moveOnShelf = fraction => page.mouse.move(fresh.x + fresh.width * fraction,
    fresh.y + fresh.height * 0.966);
  const beforeDrag = await readPins();
  assert.deepEqual(await page.evaluate(readSavedPins), beforeDrag);
  await moveOnShelf(0.333);
  await page.waitForTimeout(450);
  await page.mouse.down();
  try {
    await page.waitForTimeout(120);
    for (const x of [327, 337]) {
      await moveOnShelf(x / 960);
      await page.waitForTimeout(140);
    }
    for (const y of [510, 484, 455, 420, 390, 360, 315]) {
      await page.mouse.move(fresh.x + fresh.width * 337 / 960, fresh.y + fresh.height * y / 540);
      await page.waitForTimeout(140);
    }
    await page.waitForTimeout(500);
    await page.keyboard.press("Escape");
    await page.waitForTimeout(500);
  } finally {
    await page.mouse.up();
  }
  await page.waitForTimeout(850);
  assert.deepEqual(await readPins(), beforeDrag, "Escape should keep the pin after leaving the native dock.");
  assert.deepEqual(await page.evaluate(readSavedPins), beforeDrag);
  assert.equal(await canvas.getAttribute("data-docking-drag"), null);
  console.log("Verified Escape preserves the pin outside the GTK dock.");

  await moveOnShelf(0.333);
  await page.waitForTimeout(450);
  await page.mouse.down();
  const firefox = "firefox-stable.desktop";
  const originalIndex = beforeDrag.indexOf(firefox);
  try {
    const accelerated = await page.locator("[data-browser-shelf]").count() === 1;
    assert.equal(await canvas.getAttribute("data-docking-drag") !== null, accelerated);
    for (let step = 1; step <= 12; step++) {
      await moveOnShelf(0.333 + 0.009 * step);
      await page.waitForTimeout(100);
    }
    await page.waitForTimeout(850);
    const held = await readPins();
    assert.deepEqual([...held].sort(), [...beforeDrag].sort());
    assert.ok(held.indexOf(firefox) > originalIndex);
    assert.deepEqual(await page.evaluate(readSavedPins), beforeDrag, "Save the final pin order at drag-end.");
  } finally {
    await page.mouse.up();
  }
  for (let attempt = 0; attempt < 30; attempt++) {
    const saved = await page.evaluate(readSavedPins);
    if (saved.indexOf(firefox) > originalIndex) break;
    await page.waitForTimeout(100);
  }
  const persisted = await page.evaluate(readSavedPins);
  assert.ok(persisted.indexOf(firefox) > originalIndex);
  assert.deepEqual([...persisted].sort(), [...beforeDrag].sort());
  assert.deepEqual(persisted, await readPins(), "Persist the final native pin order.");
  assert.equal(await canvas.getAttribute("data-docking-drag"), null);
  await page.mouse.move(fresh.x + fresh.width * 0.15, fresh.y + fresh.height * 0.6);
  await page.mouse.down();
  try {
    assert.equal(await canvas.getAttribute("data-docking-drag"), null, "Use normal input outside the live dock.");
  } finally {
    await page.mouse.up();
  }
  console.log("Verified live pin reordering in GTK and a single final persisted order.");
} finally {
  await browser?.close();
  server.close();
}
