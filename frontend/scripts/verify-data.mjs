import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
const root = resolve(process.argv[2] ?? "public/data");
const json = (path) => JSON.parse(readFileSync(resolve(root, path), "utf8"));
const manifest = json("manifest.json");
if (manifest.schema !== "chimera.lab-export/1.0")
  throw new Error("Unsupported export schema");
for (const [path, ref] of Object.entries(manifest.files)) {
  const bytes = readFileSync(resolve(root, path));
  if (
    bytes.length !== ref.bytes ||
    createHash("sha256").update(bytes).digest("hex") !== ref.sha256
  )
    throw new Error("Data checksum mismatch: " + path);
}
const index = json("index.json");
if (!index.recordings.some((record) => record.id === index.default_recording))
  throw new Error("Default recording missing");
for (const entry of index.recordings) {
  const record = json(entry.path);
  if (record.id !== entry.id || record.schema !== "chimera.lab-recording/1.0")
    throw new Error("Recording identity mismatch");
  const text = JSON.stringify(record);
  if (/\/home\/|\/mnt\/[a-z]\/|[A-Z]:\\\\Users\\\\/.test(text))
    throw new Error("Workstation path in public recording");
}
console.log(
  "Verified " +
    Object.keys(manifest.files).length +
    " packaged assets and " +
    index.recordings.length +
    " recordings",
);
