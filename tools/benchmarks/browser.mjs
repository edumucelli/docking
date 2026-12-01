import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { createReadStream } from "node:fs";
import { mkdir, readdir, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { parseArgs } from "node:util";

const { values } = parseArgs({
  options: {
    target: { type: "string" },
    output: { type: "string" },
    host: { type: "string" },
    trials: { type: "string", default: "3" },
  },
});
assert.ok(values.target && values.output && ["primary", "secondary", "ci"].includes(values.host),
  "Pass --target, --output and --host.");
const trials = Number(values.trials);
assert.ok(Number.isSafeInteger(trials) && trials > 0, "Use a positive trial count.");
const target = path.resolve(values.target);
const output = path.resolve(values.output);
await mkdir(output, { recursive: true });
assert.equal((await readdir(output)).length, 0, "Use an empty output directory.");

const require = createRequire(path.join(target, "website/package.json"));
const { chromium } = require("playwright");
const website = (name) => pathToFileURL(path.join(target, "website", name)).href;
const { websiteServer } = await import(website("serve.mjs"));
const { imageName, snapshotName, motionSnapshotName, poseTableName } = await import(website("dist/live/asset.mjs"));
const server = websiteServer();
await new Promise((resolve, reject) => server.once("error", reject).listen(0, "127.0.0.1", resolve));
const origin = `http://127.0.0.1:${server.address().port}`;
const results = {
  complete: false,
  environment: {
    host: values.host,
    target: execFileSync("git", ["-C", target, "rev-parse", "HEAD"], { encoding: "utf8" }).trim(),
    harness: execFileSync("git", ["-C", fileURLToPath(new URL(".", import.meta.url)), "rev-parse", "HEAD"],
      { encoding: "utf8" }).trim(),
    image: imageName,
    playwright: require("playwright/package.json").version,
    viewport: { width: 1440, height: 1020 },
  },
  observations: [],
};

async function guestReady(page, button) {
  await button.evaluate((element) => element.addEventListener("click", () => {
    window.benchmarkStarted = performance.now();
  }, { capture: true, once: true }));
  await button.click();
  const elapsed = await page.waitForFunction(() => {
    const section = document.querySelector("#try-docking");
    if (section.dataset.demoState === "failed") throw new Error("The live guest failed.");
    if (section.dataset.demoState !== "ready") return false;
    const canvas = section.querySelector("[data-demo-screen] canvas");
    if (!canvas || canvas.width !== 960 || canvas.height !== 540) return false;
    const context = canvas.getContext("2d");
    const center = context.getImageData(200, 200, 1, 1).data;
    const edge = context.getImageData(19, 518, 1, 1).data;
    return center[1] > 50 && center[3] === 255 && edge[1] > 50 && edge[3] === 255
      && performance.now() - window.benchmarkStarted;
  }, null, { timeout: 255_000 });
  return elapsed.jsonValue();
}

async function hover(page, canvas) {
  await canvas.scrollIntoViewIfNeeded();
  const box = await canvas.boundingBox();
  assert.ok(box);
  await page.mouse.move(box.x + box.width * 0.15, box.y + box.height * 0.40);
  await canvas.evaluate((element) => {
    const region = { x: 200, y: 468, width: 190, height: 60 };
    const capture = new OffscreenCanvas(element.width, element.height).getContext(
      "2d", { willReadFrequently: true },
    );
    const overlay = document.querySelector("[data-browser-shelf]");
    function pixels() {
      capture.drawImage(element, 0, 0);
      if (overlay) capture.drawImage(overlay, 0, element.height - overlay.height);
      return capture.getImageData(region.x, region.y, region.width, region.height).data;
    }
    const before = pixels();
    window.benchmarkHover = new Promise((resolve) => {
      const deadline = setTimeout(() => resolve(null), 10_000);
      element.addEventListener("pointermove", () => {
        const started = performance.now();
        function sample(now) {
          const after = pixels();
          let changed = 0;
          for (let index = 0; index < before.length; index += 4) {
            changed += Math.abs(after[index] - before[index])
              + Math.abs(after[index + 1] - before[index + 1])
              + Math.abs(after[index + 2] - before[index + 2]) > 48 ? 1 : 0;
          }
          if (changed >= 50) {
            clearTimeout(deadline);
            resolve(performance.now() - started);
          } else if (now - started < 10_000) {
            requestAnimationFrame(sample);
          }
        }
        requestAnimationFrame(sample);
      }, { capture: true, once: true });
    });
  });
  await page.mouse.move(box.x + box.width * 0.296, box.y + box.height * 0.966);
  return page.evaluate(() => window.benchmarkHover);
}

let browser;
try {
  const probe = await fetch(`${origin}/live/${imageName}`, { headers: { Range: "bytes=0-0" } });
  assert.equal(probe.status, 206, "Build the preview guest and sidecars before benchmarking.");
  assert.equal((await probe.arrayBuffer()).byteLength, 1);
  browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, chromiumSandbox: true });
  results.environment.browser = browser.version();
  for (let trial = 0; trial < trials; trial++) {
    const modes = trial % 2 ? ["native", "motion"] : ["motion", "native"];
    for (const mode of modes) {
      const context = await browser.newContext({
        viewport: results.environment.viewport,
        reducedMotion: mode === "native" ? "reduce" : "no-preference",
      });
      try {
        await context.route("**/*", (route) => route.request().url().startsWith(origin)
          ? route.continue() : route.abort());
        const page = await context.newPage();
        let imageResponseBytes = 0;
        page.on("response", (response) => {
          if (response.status() === 206 && response.url().endsWith(imageName)) {
            imageResponseBytes += Number(response.headers()["content-length"] || 0);
          }
        });
        const section = page.locator("#try-docking");
        await page.goto(origin + "/#try-docking");
        const firstFramebufferMs = await guestReady(page, section.locator("[data-demo-start]"));
        const canvas = section.locator("[data-demo-screen] canvas").first();
        assert.equal(await section.locator("[data-browser-shelf]").count(), mode === "motion" ? 1 : 0);
        const hoverMs = await hover(page, canvas);
        assert.ok(hoverMs !== null, "The shelf must visibly respond to real pointer input.");
        const startupImageBytes = imageResponseBytes;
        const resetFramebufferMs = await guestReady(page, section.locator("[data-demo-reset]"));
        results.observations.push({
          mode, trial, firstFramebufferMs, hoverMs, resetFramebufferMs,
          firstImageResponseBytes: startupImageBytes,
          resetImageResponseBytes: imageResponseBytes - startupImageBytes,
        });
        await writeFile(path.join(output, "browser.json"), JSON.stringify(results, null, 2) + "\n");
      } finally {
        await context.close();
      }
    }
  }
  results.environment.assetSha256 = {};
  for (const name of [imageName, snapshotName, motionSnapshotName, poseTableName]) {
    const hash = createHash("sha256");
    for await (const bytes of createReadStream(path.join(target, "website/dist/live", name))) {
      hash.update(bytes);
    }
    results.environment.assetSha256[name] = hash.digest("hex");
  }
  results.complete = true;
  await writeFile(path.join(output, "browser.json"), JSON.stringify(results, null, 2) + "\n");
} finally {
  await browser?.close();
  server.close();
}
