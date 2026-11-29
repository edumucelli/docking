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
    await route.fulfill({ response, body: source.replace("  let channel;", "  window.testGuest = vm;\n  let channel;") });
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
  const pins = await page.evaluate(async () => {
    const result = await window.testGuest.exec("sh", ["-ec", `
      pid=$(pgrep -f '^/usr/bin/python3 -m docking.launcher$')
      export DBUS_SESSION_BUS_ADDRESS=$(tr '\\000' '\\n' </proc/$pid/environ | sed -n 's/^DBUS_SESSION_BUS_ADDRESS=//p')
      dbus-send --session --print-reply --reply-timeout=20000 --dest=org.docking.Docking \
        /org/docking/Docking org.docking.Docking.Items1.ListPinnedIds
    `]);
    if (result.exitCode) throw new Error(result.stderr);
    return Array.from(result.stdout.matchAll(/string "([^"]+)"/g), (match) => match[1]);
  });
  assert.equal(pins.length, 11);
  assert.ok(pins.includes("applet://clock"));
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

  await page.mouse.click(box.x + box.width * 0.567, box.y + box.height * 0.966);
  await page.waitForFunction(() => {
    const canvas = document.querySelector("[data-demo-screen] canvas");
    const { width, height } = canvas;
    const pixels = canvas.getContext("2d").getImageData(width * 0.47, height * 0.72, width * 0.1, height * 0.12).data;
    for (let i = 0; i < pixels.length; i += 4) {
      if (pixels[i] > 190 && pixels[i + 1] > 190 && pixels[i + 2] > 190) return true;
    }
    return false;
  }, null, { timeout: 15_000 });
  console.log("Verified the Clock applet opened its calendar.");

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
} finally {
  await browser?.close();
  server.close();
}
