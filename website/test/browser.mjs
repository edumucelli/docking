import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { chromium } from "playwright";
import { imageName } from "../live/asset.mjs";
import { websiteServer } from "../serve.mjs";

const server = websiteServer();
let browser;
let origin;

before(async () => {
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  origin = `http://127.0.0.1:${server.address().port}`;
  browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, headless: true });
});
after(async () => {
  await browser?.close();
  server.close();
});

async function newContext(options) {
  const context = await browser.newContext(options);
  // Tests must not depend on fonts, release APIs, or any other remote service.
  await context.route("**/*", (route) => route.request().url().startsWith(origin)
    ? route.continue() : route.abort());
  await context.route("**/" + imageName, (route) => route.fulfill({ status: 404 }));
  return context;
}

for (const javaScriptEnabled of [true, false]) {
  for (const lang of ["en", "pt", "fr", "es"]) {
    test(`${lang}: desktop and mobile with JavaScript ${javaScriptEnabled ? "on" : "off"}`, async (t) => {
      const context = await newContext({ javaScriptEnabled, locale: lang, viewport: { width: 1365, height: 900 } });
      t.after(() => context.close());
      const page = await context.newPage();
      const errors = [];
      page.on("pageerror", (error) => errors.push(error.message));
      await page.goto(origin + (lang === "en" ? "/" : `/${lang}/`));
      assert.equal(await page.locator("html").getAttribute("lang"), lang);
      assert.equal(await page.locator("[data-applet-card]:visible").count(), 65);
      assert.equal(await page.locator("h1").evaluate((el) => getComputedStyle(el).opacity), "1");
      assert.equal(await page.locator('img[src="/hero.gif"]').evaluate((el) => new URL(el.currentSrc).pathname), "/hero.gif");
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
      const installEntry = page.locator('main > section a[href="#install"]');
      assert.equal(await installEntry.count(), 2);
      await installEntry.first().click();
      assert.equal(new URL(page.url()).hash, "#install");
      const standalone = page.locator("#standalone-packages");
      const managers = page.locator("#package-managers");
      await page.locator('a[href="#package-managers"]').click();
      const aptInstall = managers.locator("#apt-install");
      await aptInstall.locator("summary").click();
      assert.equal(await aptInstall.evaluate((el) => el.open), true);
      const aptCommand = page.locator("#apt-setup-command");
      assert.ok((await aptCommand.textContent()).includes("https://docking.cc/install.sh"));
      assert.equal(await aptInstall.locator('a[href="/install.sh.txt"]').isVisible(), true);
      const copyAptSetup = aptInstall.locator("[data-copy-install]");
      if (javaScriptEnabled) {
        await context.grantPermissions(["clipboard-read", "clipboard-write"], { origin });
        await copyAptSetup.click();
        await aptInstall.locator("[data-install-copied]").waitFor();
        assert.equal(await page.evaluate(() => navigator.clipboard.readText()), await aptCommand.textContent());
      } else {
        assert.equal(await copyAptSetup.isVisible(), false);
      }
      const windowsInstall = page.locator("#windows-install");
      const windowsDownload = page.locator('#install a[href$="-setup.exe"]');
      const windowsDownloadUrl = await windowsDownload.getAttribute("href");
      assert.equal(await standalone.locator("details").last().getAttribute("id"), "windows-install");
      assert.equal(await windowsInstall.evaluate((el) => el.open), false);
      assert.equal(await windowsInstall.locator("a").first().isVisible(), false);
      await windowsInstall.locator("summary").click();
      assert.equal(await windowsInstall.evaluate((el) => el.open), true);
      assert.equal(await windowsInstall.locator("a").first().isVisible(), true);
      assert.ok((await windowsInstall.locator("pre").textContent()).includes("Get-FileHash"));
      assert.equal(await windowsInstall.locator('a[href*="/blob/"]').count(), 0);
      await windowsInstall.locator("summary").press("Enter");
      assert.equal(await windowsInstall.evaluate((el) => el.open), false);
      if (javaScriptEnabled) {
        const query = { en: "weather", pt: "relogio", fr: "meteo", es: "bluetooth" }[lang];
        await page.locator("#applet-search").fill(query);
        assert.equal(await page.locator("[data-applet-card]:visible").count(), 1);
        await page.locator("#applet-search").fill("no-matching-applet-xyz");
        assert.equal(await page.locator("[data-applet-card]:visible").count(), 0);
        assert.equal(await page.locator("#applet-empty-state").isVisible(), true);
        await page.locator("#applet-search").fill("");
        await page.locator('[data-applet-category="System & Power"]').click();
        const categories = await page.locator("[data-applet-card]:visible")
          .evaluateAll((elements) => elements.map((el) => el.dataset.category));
        assert.ok(categories.length > 0 && categories.every((value) => value === "System & Power"));
        await page.locator('[data-applet-category="All"]').click();
        await page.locator('[data-install-arch-option="arm64"]').click();
        assert.ok((await page.locator("[data-install-link]").first().getAttribute("href")).includes("aarch64"));
        assert.equal(await windowsDownload.getAttribute("href"), windowsDownloadUrl);
      } else {
        assert.equal(await page.locator("#applet-controls").isVisible(), false);
      }
      await page.setViewportSize({ width: 390, height: 844 });
      await aptInstall.locator("summary").click();
      await aptInstall.locator("summary").click();
      assert.equal(await aptCommand.isVisible(), true);
      const rpmInstall = managers.locator("#rpm-install");
      await rpmInstall.locator("summary").click();
      assert.equal(await rpmInstall.evaluate((el) => el.open), true);
      if (javaScriptEnabled) {
        await rpmInstall.locator("[data-copy-install]").click();
        await rpmInstall.locator("[data-install-copied]").waitFor();
        assert.equal(await page.evaluate(() => navigator.clipboard.readText()), await aptCommand.textContent());
      }
      assert.equal(await standalone.locator('a[href$=".deb"]').isVisible(), true);
      assert.equal(await standalone.locator('a[href$=".rpm"]').isVisible(), true);
      assert.equal(await rpmInstall.locator("#fedora-release-command").isVisible(), true);
      for (const id of ["arch-install", "nix-install"]) {
        const option = managers.locator(`#${id}`);
        await option.locator("summary").click();
        assert.equal(await option.locator("pre").isVisible(), true);
      }
      await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
      assert.equal(await page.locator("h1").isVisible(), true);
      if (javaScriptEnabled) {
        await page.locator("#mobile-dock-toggle").click();
        assert.equal(await page.locator("#mobile-dock-toggle").getAttribute("aria-expanded"), "true");
        assert.equal(await page.locator("#mobile-dock-menu").isVisible(), true);
        await page.locator("#mobile-dock-toggle").click();
      } else {
        assert.equal(await page.locator("#mobile-dock-menu").isVisible(), true);
      }
      await windowsInstall.locator("summary").click();
      assert.equal(await windowsInstall.evaluate((el) => el.open), true);
      assert.equal(await windowsInstall.locator("a").first().isVisible(), true);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
      assert.deepEqual(errors, []);
    });
  }
}

test("compiled styles preserve the custom theme and keyboard focus", async (t) => {
  const context = await newContext({ locale: "en", reducedMotion: "no-preference" });
  t.after(() => context.close());
  const page = await context.newPage();
  await page.goto(origin);
  assert.equal(await page.locator("body").evaluate((el) => getComputedStyle(el).backgroundColor), "rgb(16, 24, 39)");
  assert.equal(await page.locator(".animate-marquee").evaluate((el) => getComputedStyle(el).animationName), "marquee");
  assert.equal(await page.locator(".animate-marquee").evaluate((el) => getComputedStyle(el).animationDuration), "24s");
  assert.notEqual(await page.locator(".shadow-soft").first().evaluate((el) => getComputedStyle(el).boxShadow), "none");
  assert.notEqual(await page.locator('[class~="bg-linear-to-r/srgb"]').first().evaluate((el) => getComputedStyle(el).backgroundImage), "none");
  assert.equal(await page.locator("[data-applet-card]").first().evaluate((el) => getComputedStyle(el).borderColor), "rgb(229, 231, 235)");
  assert.equal(await page.locator("[data-applet-card]").first().evaluate((el) => getComputedStyle(el).backgroundImage), "none");
  await page.locator("#applet-search").focus();
  assert.equal(await page.locator("#applet-search").evaluate((el) => getComputedStyle(el).outlineWidth), "2px");
});

for (const locale of ["pt-BR", "fr-CA", "es-MX", "de-DE"]) {
  test(`${locale}: language suggestions respect URLs and explicit choices`, async (t) => {
    const context = await newContext({ locale });
    t.after(() => context.close());
    const page = await context.newPage();
    await page.goto(`${origin}/?test=1#features`);
    assert.equal(new URL(page.url()).pathname, "/", "browser language must not force a redirect");
    const language = locale.slice(0, 2);
    assert.equal(await page.locator("#language-suggestion").isVisible(), language !== "de");
    if (language !== "de") {
      assert.equal(await page.locator("#language-suggestion-link").getAttribute("href"), `/${language}/?test=1#features`);
      await page.locator("#language-suggestion-link").click();
      assert.equal(new URL(page.url()).pathname, `/${language}/`);
      assert.equal(await page.evaluate(() => localStorage.getItem("docking-language")), language);
      await page.goto(`${origin}/`);
      await page.locator("#language-suggestion-dismiss").click();
      await page.reload();
      assert.equal(await page.locator("#language-suggestion").isVisible(), false);
      await page.locator('[data-language-nav] a[hreflang="fr"]').click();
      assert.equal(new URL(page.url()).pathname, "/fr/");
      assert.equal(await page.evaluate(() => localStorage.getItem("docking-language")), "fr");
    }
  });
}

test("blocked storage and reduced motion preserve navigation and content", async (t) => {
  const context = await newContext({ locale: "fr-FR", reducedMotion: "reduce" });
  t.after(() => context.close());
  await context.addInitScript(() => Object.defineProperty(window, "localStorage", {
    get() { throw new DOMException("Storage blocked", "SecurityError"); },
  }));
  const page = await context.newPage();
  await page.goto(`${origin}/`);
  assert.equal(await page.locator("#language-suggestion").isVisible(), true);
  assert.equal(await page.locator('img[src="/hero.gif"]').evaluate((el) => new URL(el.currentSrc).pathname), "/hero-still.webp");
  await page.locator("#applet-search").fill("clock");
  assert.equal(await page.locator("[data-applet-card]:visible").count(), 1);
  assert.equal(await page.locator(".animate-marquee").evaluate((el) => getComputedStyle(el).animationName), "none");
});

test("the GIF starts without a guest and switching back cancels loading", async (t) => {
  const context = await newContext({ viewport: { width: 1440, height: 1020 } });
  const resumeRequest = Promise.withResolvers();
  const routeFinished = Promise.withResolvers();
  t.after(() => {
    resumeRequest.resolve();
    return context.close();
  });
  let imageRequests = 0;
  await context.route("**/" + imageName, async (route) => {
    imageRequests++;
    await resumeRequest.promise;
    await route.abort().catch(() => {});
    routeFinished.resolve();
  });
  const page = await context.newPage();
  await page.goto(origin + "/#try-docking");
  const demo = page.locator("#try-docking");
  const gif = demo.locator("[data-demo-gif]");
  const live = demo.locator("[data-demo-start]");
  assert.equal(await gif.count(), 1);
  const motion = (live) => page.waitForFunction((live) => {
    const image = document.querySelector('[data-demo-preview] img');
    const marquee = document.querySelector(".animate-marquee");
    return image.currentSrc && new URL(image.currentSrc).pathname === (live ? "/hero-still.webp" : "/hero.gif") &&
      (marquee.style.animationPlayState === "paused") === live;
  }, live);
  await motion(false);
  assert.equal(await gif.getAttribute("aria-pressed"), "true");
  assert.equal(imageRequests, 0);
  const requested = page.waitForRequest("**/" + imageName);
  await live.click();
  await requested;
  await motion(true);
  assert.equal(await live.getAttribute("aria-pressed"), "true");
  await gif.click();
  await motion(false);
  assert.equal(await demo.getAttribute("data-demo-state"), "idle");
  assert.equal(await demo.locator("canvas").count(), 0);
  assert.equal(imageRequests, 1);
  resumeRequest.resolve();
  await routeFinished.promise;
});

test("live demo keeps its poster and recovery controls after an image failure", async (t) => {
  const context = await newContext({ viewport: { width: 1365, height: 900 } });
  t.after(() => context.close());
  await context.route("**/" + imageName, (route) => route.fulfill({ status: 404 }));
  const page = await context.newPage();
  await page.goto(origin + "/");
  const demo = page.locator("#try-docking");
  await demo.locator("[data-demo-start]").click();
  await page.locator('#try-docking[data-demo-state="failed"]').waitFor();
  assert.equal(await demo.locator("[data-demo-preview]").isVisible(), true);
  assert.equal(await demo.locator("[data-demo-start]").isVisible(), true);
  assert.equal(await demo.locator('a[href="/tours/overview.mp4"]').isVisible(), true);
});

test("live demo honors reduced data usage and allows a manual start", async (t) => {
  const context = await newContext({ viewport: { width: 1365, height: 900 } });
  t.after(() => context.close());
  await context.addInitScript(() => Object.defineProperty(navigator, "connection", { value: { saveData: true } }));
  let imageRequests = 0;
  await context.route("**/" + imageName, (route) => {
    imageRequests++;
    return route.fulfill({ status: 404 });
  });
  const page = await context.newPage();
  await page.goto(origin + "/");
  const demo = page.locator("#try-docking");
  await demo.scrollIntoViewIfNeeded();
  await page.locator('#try-docking[data-demo-state="idle"]').waitFor();
  assert.equal(imageRequests, 0);
  await demo.locator("[data-demo-start]").click();
  await page.locator('#try-docking[data-demo-state="failed"]').waitFor();
  assert.equal(imageRequests, 1);
});

test("live demo offers the tour when JSPI is unavailable", async (t) => {
  const context = await newContext({ viewport: { width: 1365, height: 900 } });
  t.after(() => context.close());
  await context.addInitScript(() => Object.defineProperty(WebAssembly, "Suspending", { value: undefined }));
  const page = await context.newPage();
  await page.goto(origin + "/fr/");
  const fallback = page.locator('#try-docking[data-demo-state="unsupported"]');
  await fallback.waitFor();
  assert.equal(await fallback.locator("[data-demo-preview]").isVisible(), true);
  assert.equal(await fallback.locator("[data-demo-start]").isVisible(), false);
  assert.equal(await fallback.locator("[data-demo-message=unsupported]").textContent(),
    "Ce navigateur ne peut pas exécuter le bureau interactif. Vous pouvez voir la présentation.");
});
