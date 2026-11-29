import assert from "node:assert/strict";
import { readFile, readdir, stat } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";
import { parse } from "parse5";
import { applets } from "../applets.mjs";
import { attribute, collectMessages, languages, walk } from "../build.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const dist = path.join(root, "dist");
const source = await readFile(path.join(root, "index.html"), "utf8");
const catalog = JSON.parse(await readFile(path.join(root, "translations.json"), "utf8"));
const guide = await readFile(path.join(root, "../docs/INSTALLATION.md"), "utf8");
const text = (node) => node.nodeName === "#text" ? node.value : (node.childNodes || []).map(text).join("");
function find(document, predicate) {
  const nodes = [];
  walk(document, (node) => { if (predicate(node)) nodes.push(node); });
  return nodes;
}
const byTag = (document, tag) => find(document, (node) => node.tagName === tag);
const byAttr = (document, name, value) => find(document, (node) => attribute(node, name)?.value === value);

test("translations cover all visible copy and accessible labels", () => {
  for (const message of collectMessages(source).filter((value) => /[a-zA-Z]/.test(value))) {
    for (const lang of ["pt", "fr", "es"]) assert.ok(catalog[message]?.[lang], `${lang}: ${message}`);
  }
});

for (const [lang, route] of Object.entries(languages)) {
  test(`${lang}: static pages expose localized metadata, content and reciprocal alternates`, async () => {
    const errors = [];
    const html = await readFile(path.join(dist, route, "index.html"), "utf8");
    const document = parse(html, { onParseError: (error) => errors.push(error.code) });
    assert.deepEqual(errors, []);
    assert.equal(attribute(byTag(document, "html")[0], "lang").value, lang);
    assert.equal(byTag(document, "h1").length, 1);
    assert.equal(byTag(document, "title").length, 1);
    const title = text(byTag(document, "title")[0]);
    const expectedTitle = "Docking - Free Desktop Dock for Linux, BSD & Windows";
    assert.equal(title, lang === "en" ? expectedTitle : catalog[expectedTitle][lang]);
    const url = `https://docking.cc/${route}`;
    assert.equal(byAttr(document, "rel", "canonical").length, 1);
    assert.equal(attribute(byAttr(document, "rel", "canonical")[0], "href").value, url);
    assert.equal(attribute(byAttr(document, "property", "og:url")[0], "content").value, url);
    assert.equal(attribute(byAttr(document, "property", "og:title")[0], "content").value, title);
    assert.equal(attribute(byAttr(document, "name", "twitter:title")[0], "content").value, title);
    const description = attribute(byAttr(document, "name", "description")[0], "content").value;
    for (const [name, key] of [["property", "og:description"], ["name", "twitter:description"]]) {
      assert.equal(attribute(byAttr(document, name, key)[0], "content").value, description);
    }
    const alternates = byAttr(document, "rel", "alternate");
    assert.equal(alternates.length, 5);
    for (const [alternate, target] of Object.entries({ ...languages, "x-default": "" })) {
      const link = alternates.find((node) => attribute(node, "hreflang").value === alternate);
      assert.equal(attribute(link, "href").value, `https://docking.cc/${target}`);
    }
    const cards = byAttr(document, "data-applet-card", "");
    assert.equal(cards.length, applets.length);
    assert.equal(text(byAttr(document, "id", "applet-total-count")[0]), String(cards.length));
    assert.ok(cards.every((card) => !attribute(card, "hidden")));
    cards.forEach((card, index) => {
      const [category, icon, title, description] = applets[index];
      const translate = (message) => lang === "en" ? message : catalog[message][lang];
      assert.equal(attribute(card, "data-category").value, category);
      assert.equal(attribute(byTag(card, "img")[0], "src").value, `/icons/${icon}.png`);
      assert.equal(text(byTag(card, "h3")[0]), translate(title));
      assert.deepEqual(byTag(card, "p").map(text), [translate(category), translate(description)]);
    });
    const command = text(byAttr(document, "id", "apt-setup-command")[0]);
    assert.match(command, /^[^\n]*curl -fsSL https:\/\/docking\.cc\/install\.sh[^\n]*$/);
    assert.ok(guide.includes(command), "website and guide must show the same command");
    const apt = byAttr(document, "id", "apt-install")[0];
    assert.equal(byAttr(apt, "href", "/install.sh.txt").length, 1);
    assert.ok(attribute(byAttr(apt, "href", "/install.sh")[0], "download"));
    const rpm = byAttr(document, "id", "rpm-install")[0];
    assert.equal(text(byAttr(rpm, "id", "rpm-setup-command")[0]), command);
    assert.equal(byAttr(rpm, "href", "/install.sh.txt").length, 1);
    assert.ok(attribute(byAttr(rpm, "href", "/install.sh")[0], "download"));
    const standalone = byAttr(document, "id", "standalone-packages")[0];
    const managers = byAttr(document, "id", "package-managers")[0];
    assert.ok(standalone && managers, "install choices have separate sections");
    assert.equal(byAttr(standalone, "data-install-link", "").length, 7);
    assert.equal(byAttr(managers, "data-install-link", "").length, 0);
    assert.equal(byAttr(managers, "id", "apt-install").length, 1);
    const ppa = byAttr(managers, "id", "ppa-install")[0];
    const ppaCommands = text(byTag(ppa, "pre")[0]);
    assert.match(ppaCommands, /^sudo add-apt-repository ppa:docking\/docking\n/);
    assert.ok(guide.includes(ppaCommands), "website and guide must show the same PPA commands");
    assert.equal(byAttr(managers, "id", "rpm-install").length, 1);
    const fedora = byAttr(rpm, "id", "fedora-release-command")[0];
    const arch = byAttr(managers, "id", "arch-install")[0];
    const nix = byAttr(managers, "id", "nix-install")[0];
    assert.equal(text(fedora), "sudo dnf install ./PACKAGE.rpm");
    assert.equal(text(byTag(arch, "pre")[0]), "sudo pacman -U ./PACKAGE_FILE");
    assert.equal(byAttr(arch, "href", "#standalone-packages").length, 1);
    const nixCommand = text(byTag(nix, "pre")[0]);
    assert.match(nixCommand, / run github:edumucelli\/docking$/);
    for (const installCommand of [text(fedora), text(byTag(arch, "pre")[0]), nixCommand]) {
      assert.ok(guide.includes(installCommand), "website and guide must show the same install commands");
    }
    const bsd = byAttr(standalone, "id", "bsd-install")[0];
    assert.ok(byTag(bsd, "a").some((link) => attribute(link, "href")?.value.endsWith("#freebsd-ports")));
    const englishCommands = byTag(parse(source), "pre").map(text);
    assert.deepEqual(byTag(document, "pre").map(text), englishCommands, "installation commands must remain unchanged");
    const scriptSources = byTag(document, "script")
      .map((node) => attribute(node, "src")?.value)
      .filter(Boolean);
    assert.deepEqual(scriptSources, ["/app.js"], "load only the local application script");
    const image = byTag(document, "img").find((node) => attribute(node, "src")?.value === "/hero.gif");
    assert.equal(attribute(image, "fetchpriority").value, "high");
    assert.equal(attribute(image, "width").value, "960");
    assert.equal(attribute(image, "height").value, "540");
    const picture = byTag(document, "picture")[0];
    const sources = byTag(picture, "source");
    assert.ok(sources.some((node) => attribute(node, "media")?.value === "(prefers-reduced-motion: reduce)"));
    const offscreen = sources.find((node) => attribute(node, "data-demo-still"));
    assert.equal(attribute(offscreen, "media")?.value, "not all");
  });

  test(`${lang}: structured data matches the visible page and FAQ`, async () => {
    const document = parse(await readFile(path.join(dist, route, "index.html"), "utf8"));
    const data = byAttr(document, "type", "application/ld+json").map((node) => JSON.parse(text(node)));
    const graph = data.find((item) => item["@graph"])["@graph"];
    assert.ok(graph.some((item) => item["@type"] === "WebSite" && item.name === "Docking"));
    const page = graph.find((item) => item["@type"] === "WebPage");
    assert.equal(page.inLanguage, lang);
    assert.equal(page.url, `https://docking.cc/${route}`);
    const app = graph.find((item) => item["@type"].includes("SoftwareApplication"));
    assert.equal(app.description, attribute(byAttr(document, "name", "description")[0], "content").value);
    assert.equal(app.applicationCategory, "UtilitiesApplication");
    assert.equal(app.offers.price, "0");
    assert.ok(!app.aggregateRating && !app.review, "do not invent ratings for rich results");
    const faq = data.find((item) => item["@type"] === "FAQPage");
    const visible = byTag(byAttr(document, "id", "faq")[0], "details");
    assert.equal(faq.mainEntity.length, visible.length);
    faq.mainEntity.forEach((question, index) => {
      assert.equal(question.name, text(byTag(visible[index], "summary")[0]).trim());
      assert.equal(question.acceptedAnswer.text, text(byTag(visible[index], "p")[0]).trim());
    });
  });

  test(`${lang}: local links, fragments and image assets resolve`, async () => {
    const document = parse(await readFile(path.join(dist, route, "index.html"), "utf8"));
    const ids = find(document, (node) => attribute(node, "id")).map((node) => attribute(node, "id").value);
    assert.equal(new Set(ids).size, ids.length, "duplicate element IDs");
    for (const node of find(document, (node) => node.attrs)) {
      for (const name of ["href", "src", "srcset"]) {
        const value = attribute(node, name)?.value;
        if (!value) continue;
        if (value.startsWith("#")) assert.ok(ids.includes(value.slice(1)), `missing anchor ${value}`);
        if (value.startsWith("/") || value.startsWith("https://docking.cc/")) {
          const pathname = new URL(value, "https://docking.cc").pathname;
          const filename = pathname.endsWith("/") ? `${pathname}index.html` : pathname;
          assert.ok((await stat(path.join(dist, filename))).isFile(), filename);
        }
      }
      if (node.tagName === "img") {
        assert.ok(attribute(node, "alt"));
        assert.ok(Number(attribute(node, "width")?.value) > 0);
        assert.ok(Number(attribute(node, "height")?.value) > 0);
      }
    }
  });
}

test("the published installer and the readable source contain the same checked-in code", async () => {
  const script = await readFile(path.join(root, "../packaging/install.sh"));
  assert.deepEqual(await readFile(path.join(dist, "install.sh")), script);
  assert.deepEqual(await readFile(path.join(dist, "install.sh.txt")), script);
});

test("sitemap includes every canonical language URL and robots allows crawling", async () => {
  const xml = await readFile(path.join(dist, "sitemap.xml"), "utf8");
  assert.ok(xml.includes('xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'));
  assert.deepEqual([...xml.matchAll(/<loc>(.*?)<\/loc>/g)].map((match) => match[1]).sort(),
    Object.values(languages).map((route) => `https://docking.cc/${route}`).sort());
  const robots = await readFile(path.join(dist, "robots.txt"), "utf8");
  assert.ok(robots.includes("Sitemap: https://docking.cc/sitemap.xml"));
  assert.ok(!/^Disallow:\s*\/$/m.test(robots));
  assert.deepEqual(await readFile(path.join(dist, "hero.gif")), await readFile(path.join(root, "hero.gif")));
});

test("the live preview publishes only the runtime files it uses", async () => {
  const runtime = path.join(dist, "live", "unkernel");
  assert.deepEqual((await readdir(runtime)).sort(), [
    "LICENSE", "LICENSE-MIT", "THIRD-PARTY.md", "_chunks", "unkernel.wasm", "web.mjs",
  ]);
  assert.deepEqual(await readdir(path.join(runtime, "_chunks")), ["core.mjs"]);
});

test("all four tour videos are published unchanged", async () => {
  const videos = ["applets.mp4", "overview.mp4", "preferences.mp4", "search.mp4"];
  assert.deepEqual((await readdir(path.join(dist, "tours"))).sort(), videos);
  for (const video of videos) {
    assert.deepEqual(await readFile(path.join(dist, "tours", video)), await readFile(path.join(root, "tours", video)));
  }
});
