import { createReadStream } from "node:fs";
import { stat } from "node:fs/promises";
import { createServer } from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";

const types = {
  ".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".mjs": "text/javascript",
  ".png": "image/png", ".jpg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp",
  ".svg": "image/svg+xml", ".xml": "application/xml", ".wasm": "application/wasm",
  ".mp4": "video/mp4",
};

export function websiteServer(root = fileURLToPath(new URL("./dist", import.meta.url))) {
  return createServer(async (request, response) => {
    try {
      const url = new URL(request.url, "http://localhost");
      const name = decodeURIComponent(url.pathname);
      const file = path.resolve(root, "." + (name.endsWith("/") ? name + "index.html" : name));
      if (!file.startsWith(root + path.sep)) return response.writeHead(403).end();
      const { size } = await stat(file);
      const headers = {
        "Content-Type": types[path.extname(file)] || "application/octet-stream",
        "Accept-Ranges": "bytes",
        "Content-Length": size,
        "Cross-Origin-Opener-Policy": "same-origin",
        "Cross-Origin-Embedder-Policy": "require-corp",
      };
      const range = request.headers.range;
      let start = 0;
      let end = size - 1;
      if (range) {
        const bounds = /^bytes=(\d+)-(\d*)$/.exec(range);
        if (bounds) {
          start = Number(bounds[1]);
          if (bounds[2]) end = Math.min(Number(bounds[2]), end);
        }
        if (!bounds || start > end) {
          return response.writeHead(416, { "Content-Range": `bytes */${size}` }).end();
        }
        headers["Content-Range"] = `bytes ${start}-${end}/${size}`;
        headers["Content-Length"] = end - start + 1;
      }
      response.writeHead(range ? 206 : 200, headers);
      if (request.method === "HEAD" || size === 0) return response.end();
      const stream = createReadStream(file, { start, end });
      stream.on("error", () => response.destroy());
      response.on("close", () => stream.destroy());
      stream.pipe(response);
    } catch {
      if (!response.headersSent) response.writeHead(404);
      response.end();
    }
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  websiteServer().listen(8000, "127.0.0.1", () => console.log("http://127.0.0.1:8000"));
}
