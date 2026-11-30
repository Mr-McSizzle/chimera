import { createServer } from "node:http";
import { readFile, stat } from "node:fs/promises";
import { resolve, sep, extname } from "node:path";
const root = resolve(process.env.CHIMERA_DIST ?? "dist");
const port = Number(process.env.PORT ?? 4174);
const mime = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json",
  ".png": "image/png",
  ".woff": "font/woff",
  ".woff2": "font/woff2",
  ".txt": "text/plain; charset=utf-8",
  ".f32": "application/octet-stream",
  ".npz": "application/octet-stream",
};
const rules = (await readFile(resolve(root, "_headers"), "utf8")).split(
  /\r?\n/,
);
const blocks = [];
let block = null;
for (const line of rules) {
  if (line && !line.startsWith(" ")) {
    block = { pattern: line, headers: {} };
    blocks.push(block);
  } else if (block && line.trim()) {
    const colon = line.indexOf(":");
    block.headers[line.slice(0, colon).trim()] = line.slice(colon + 1).trim();
  }
}
const server = createServer(async (request, response) => {
  const pathname = decodeURIComponent(
    new URL(request.url, "http://localhost").pathname,
  );
  const headers = {};
  for (const rule of blocks)
    if (pathname.startsWith(rule.pattern.replace(/\*$/, "")))
      Object.assign(headers, rule.headers);
  try {
    const path = resolve(
      root,
      "." + (pathname.endsWith("/") ? pathname + "index.html" : pathname),
    );
    if (!path.startsWith(root + sep) || (await stat(path)).isDirectory())
      throw new Error("Missing file");
    const bytes = await readFile(path);
    response.writeHead(200, {
      ...headers,
      "Content-Type": mime[extname(path)] ?? "application/octet-stream",
      "Content-Length": bytes.length,
    });
    response.end(request.method === "HEAD" ? undefined : bytes);
  } catch {
    response.writeHead(404, {
      ...headers,
      "Content-Type": "text/plain; charset=utf-8",
    });
    response.end("Asset not found");
  }
});
server.listen(port, "127.0.0.1", () =>
  console.log("Production-header test server http://127.0.0.1:" + port),
);
