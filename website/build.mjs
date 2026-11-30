import { access, cp, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { defaultTreeAdapter, parse, serialize } from "parse5";
import { applets, renderAppletCards } from "./applets.mjs";
import { imageName, motionSnapshotName, poseTableName, snapshotName } from "./live/asset.mjs";

export const languages = { en: "", pt: "pt/", fr: "fr/", es: "es/" };
const origin = "https://docking.cc/";
const source = path.dirname(fileURLToPath(import.meta.url));
const translatedAttributes = new Set(["alt", "title", "aria-label", "placeholder", "data-count-template"]);
const ignoredTags = new Set(["script", "style", "noscript", "pre", "code"]);

export function walk(node, visit) {
  visit(node);
  for (const child of node.childNodes || []) walk(child, visit);
}

export function attribute(node, name) {
  return node.attrs?.find((attr) => attr.name === name);
}

function translateDocument(document, translate) {
  function visit(node) {
    if (ignoredTags.has(node.tagName)) return;
    if (node.nodeName === "#text" && node.value.trim()) {
      node.value = node.value.replace(/\S[\s\S]*\S|\S/, (value) => translate(value));
    }
    for (const attr of node.attrs || []) {
      if (translatedAttributes.has(attr.name) && attr.value) attr.value = translate(attr.value);
      if (node.tagName === "meta" && attr.name === "content") {
        const key = attribute(node, "name")?.value || attribute(node, "property")?.value;
        if (["description", "og:title", "og:description", "og:image:alt", "twitter:title", "twitter:description", "twitter:image:alt"].includes(key)) {
          attr.value = translate(attr.value);
        }
      }
    }
    if (!attribute(node, "data-language-nav")) {
      for (const child of node.childNodes || []) visit(child);
    }
  }
  visit(document);
}

function parsePage(html) {
  return parse(html.replace(/^ *<!-- applet-cards -->$/m, renderAppletCards));
}

export function collectMessages(html) {
  const messages = new Set();
  translateDocument(parsePage(html), (text) => { messages.add(text); return text; });
  return [...messages];
}

export async function build() {
  const html = await readFile(path.join(source, "index.html"), "utf8");
  const messages = JSON.parse(await readFile(path.join(source, "translations.json"), "utf8"));
  const output = path.join(source, "dist");
  await rm(output, { recursive: true, force: true });
  await mkdir(output, { recursive: true });
  for (const [language, route] of Object.entries(languages)) {
    const translate = (text) => {
      if (language === "en" || !/[a-zA-Z]/.test(text)) return text;
      const value = messages[text]?.[language];
      if (!value) throw new Error(`Missing ${language} translation: ${text}`);
      return value;
    };
    const document = parsePage(html);
    translateDocument(document, translate);
    const url = origin + route;
    walk(document, (node) => {
      if (node.tagName === "html") attribute(node, "lang").value = language;
      if (attribute(node, "id")?.value === "applet-total-count") {
        defaultTreeAdapter.insertText(node, String(applets.length));
      }
      if (attribute(node, "rel")?.value === "canonical") attribute(node, "href").value = url;
      if (attribute(node, "property")?.value === "og:url") attribute(node, "content").value = url;
      if (attribute(node, "property")?.value === "og:locale") {
        attribute(node, "content").value = { en: "en_US", pt: "pt_PT", fr: "fr_FR", es: "es_ES" }[language];
      }
      if (node.tagName === "a" && attribute(node, "hreflang")?.value === language) {
        node.attrs.push({ name: "aria-current", value: "page" });
      }
      if (node.tagName === "script" && attribute(node, "type")?.value === "application/ld+json") {
        const data = JSON.parse(node.childNodes[0].value);
        if (data["@graph"]) {
          const webpage = data["@graph"].find((item) => item["@type"] === "WebPage");
          webpage["@id"] = `${url}#webpage`;
          webpage.url = url;
          webpage.inLanguage = language;
          webpage.name = translate(webpage.name);
          const app = data["@graph"].find((item) => Array.isArray(item["@type"]));
          app.description = translate(app.description);
          app.featureList = app.featureList.map(translate);
        } else if (data["@type"] === "FAQPage") {
          data["@id"] = `${url}#faq`;
          data.inLanguage = language;
          for (const question of data.mainEntity) {
            question.name = translate(question.name);
            question.acceptedAnswer.text = translate(question.acceptedAnswer.text);
          }
        }
        node.childNodes[0].value = JSON.stringify(data).replaceAll("<", "\\u003c");
      }
    });
    const alternates = Object.entries(languages).map(([lang, page]) =>
      `<link rel="alternate" hreflang="${lang}" href="${origin}${page}">`
    ).join("\n") + `\n<link rel="alternate" hreflang="x-default" href="${origin}">`;
    const rendered = serialize(document).replace("</head>", `${alternates}\n</head>`);
    await mkdir(path.join(output, route), { recursive: true });
    await writeFile(path.join(output, route, "index.html"), rendered);
  }
  // Retain previously published image URLs for existing links and cached previews.
  for (const asset of ["app.js", "robots.txt", "sitemap.xml", "hero.gif", "hero.png", "hero-still.webp", "social-preview.png", "social-preview.jpg"]) {
    await cp(path.join(source, asset), path.join(output, asset));
  }
  for (const name of ["install.sh", "install.sh.txt"]) {
    await cp(path.join(source, "../packaging/install.sh"), path.join(output, name));
  }
  await mkdir(path.join(output, "tours"));
  for (const video of ["overview.mp4", "applets.mp4", "search.mp4", "preferences.mp4"]) {
    await cp(path.join(source, "tours", video), path.join(output, "tours", video));
  }
  const live = path.join(output, "live");
  await mkdir(live);
  for (const file of ["asset.mjs", "demo.mjs", "desktop.mjs", "session.sh", "shelf.mjs", "shelf-sprites.mjs", "shelf-svg.mjs", "frame-cover.mjs"]) {
    await cp(path.join(source, "live", file), path.join(live, file));
  }
  const unkernel = path.join(source, "node_modules/unkernel");
  for (const file of ["web.mjs", "_chunks/core.mjs", "unkernel.wasm"]) {
    await cp(path.join(unkernel, "dist", file), path.join(live, "unkernel", file));
  }
  for (const file of ["LICENSE", "LICENSE-MIT", "THIRD-PARTY.md"]) {
    await cp(path.join(unkernel, file), path.join(live, "unkernel", file));
  }
  const novnc = path.join(source, "node_modules/@novnc/novnc");
  for (const entry of ["core", "vendor", "LICENSE.txt"]) {
    await cp(path.join(novnc, entry), path.join(live, "novnc", entry), { recursive: true });
  }
  // Coalesce held motion over the live dock before it can queue in GTK.
  // Keep noVNC's button-event flush and its normal desktop input cadence.
  const rfbPath = path.join(live, "novnc", "core", "rfb.js");
  let rfb = await readFile(rfbPath, "utf8");
  for (const [original, replacement] of [
    [
      "const MOUSE_MOVE_DELAY = 17;",
      '$&\nconst HOVER_MOVE_DELAY = navigator.userAgent.includes("Firefox/") ? 33 : MOUSE_MOVE_DELAY;',
    ],
    [
      "    _handleMouseMove(x, y) {",
      `$&
        const dockDrag = this._mouseButtonMask === 1 && this._canvas.hasAttribute("data-docking-drag");
        const moveDelay = dockDrag ? 72 : this._mouseButtonMask === 0 ? HOVER_MOVE_DELAY : MOUSE_MOVE_DELAY;`,
    ],
    ["timeSinceLastMove > MOUSE_MOVE_DELAY", "timeSinceLastMove > moveDelay"],
    ["MOUSE_MOVE_DELAY - timeSinceLastMove", "moveDelay - timeSinceLastMove"],
    [
      "        this._shared = 'shared' in options ? !!options.shared : true;",
      "$&\n        this._preferHextile = !!options.preferHextile;",
    ],
    [
      "            this._display = new Display(this._canvas);",
      "$&\n            this._display.dockFrameCover = options.frameCover;",
    ],
    [
      "            encs.push(encodings.encodingHextile);",
      `            if (this._preferHextile) {
                encs.splice(encs.indexOf(encodings.encodingCopyRect) + 1, 0, encodings.encodingHextile);
            } else {
                encs.push(encodings.encodingHextile);
            }`,
    ],
  ]) {
    if (!rfb.includes(original)) throw new Error(`Update the noVNC integration for ${original}`);
    rfb = rfb.replace(original, replacement);
  }
  await writeFile(rfbPath, rfb);
  const displayPath = path.join(live, "novnc", "core", "display.js");
  let display = await readFile(displayPath, "utf8");
  for (const [original, replacement] of [
    [
      "    _damage(x, y, w, h) {",
      `$&
        if (this.dockFrameCover && y === 0 && x < this.dockFrameCover.width && w > 0 && h > 0) {
            this._dockCoverDirty = true;
        }`,
    ],
    [
      "            this._damageBounds.left = this._damageBounds.top = 65535;",
      `            if (this._dockCoverDirty) {
                this._dockCoverDirty = false;
                this._dockCoverSeen = this.dockFrameCover.update(this._drawCtx) || this._dockCoverSeen;
            }
            // Keep framebuffer coordinates unchanged and replace the private pixels in the visible canvas.
            if (this._dockCoverSeen && y === 0 && h > 0 && this._fbHeight > 1) {
                const width = Math.min(w, this.dockFrameCover.width - x);
                if (width > 0) this._targetCtx.drawImage(this._backbuffer, x, 1, width, 1, vx, vy, width, 1);
            }

$&`,
    ],
  ]) {
    if (!display.includes(original)) throw new Error(`Update the noVNC display integration for ${original}`);
    display = display.replace(original, replacement);
  }
  await writeFile(displayPath, display);
  const localImage = path.join(source, "../artifacts/live", imageName);
  const demoImage = process.env.DOCKING_LIVE_DEMO_IMAGE ||
    await access(localImage).then(() => localImage, () => null);
  if (demoImage) {
    await cp(demoImage, path.join(live, imageName));
    const sidecar = demoImage + ".snapshot.gz";
    const snapshot = process.env.DOCKING_LIVE_DEMO_SNAPSHOT ||
      await access(sidecar).then(() => sidecar, () => null);
    if (snapshot) await cp(snapshot, path.join(live, snapshotName));
    const motion = demoImage + ".motion.snapshot.gz";
    const poses = demoImage + ".motion.f32";
    if (await Promise.all([motion, poses].map(file => access(file))).then(() => true, () => false)) {
      await cp(motion, path.join(live, motionSnapshotName));
      await cp(poses, path.join(live, poseTableName));
      const manifest = path.join(live, "asset.mjs");
      const assets = await readFile(manifest, "utf8");
      await writeFile(manifest, assets.replace("motionAvailable = false", "motionAvailable = true"));
    }
  }
  await cp(path.join(source, "../docking/assets/icons/applets"), path.join(output, "icons"), { recursive: true });
  for (const [size, name] of [[48, "favicon"], [256, "logo"]]) {
    await cp(path.join(source, `../packaging/deb/icons/hicolor/${size}x${size}/apps/org.docking.Docking.png`), path.join(output, `${name}.png`));
  }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) await build();
