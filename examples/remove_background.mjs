// Zero-dependency Node.js 18+ drop-in example for POST https://iloveaiimg.com/api/v1.0/removebg
// Usage: ILOVEAIIMG_API_KEY=sk_... node examples/remove_background.mjs input.jpg output.png

import fs from "node:fs/promises";
import path from "node:path";

const apiKey = process.env.ILOVEAIIMG_API_KEY;
const input = process.argv[2];
const output = process.argv[3] || "output.png";

if (!apiKey || !input) {
  console.error("Usage: ILOVEAIIMG_API_KEY=sk_... node examples/remove_background.mjs <file_or_https_url> [output.png]");
  process.exit(1);
}

let res;
if (input.startsWith("https://")) {
  res = await fetch("https://iloveaiimg.com/api/v1.0/removebg", {
    method: "POST",
    headers: {
      "X-Api-Key": apiKey,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ image_url: input, size: "auto" }),
  });
} else {
  const bytes = await fs.readFile(input);
  const ext = path.extname(input).toLowerCase();
  const mime = ext === ".png" ? "image/png" : ext === ".webp" ? "image/webp" : "image/jpeg";
  const form = new FormData();
  form.append("image_file", new Blob([bytes], { type: mime }), path.basename(input));
  form.append("size", "auto");
  res = await fetch("https://iloveaiimg.com/api/v1.0/removebg", {
    method: "POST",
    headers: { "X-Api-Key": apiKey },
    body: form,
  });
}

if (!res.ok) {
  throw new Error(`HTTP ${res.status}: ${await res.text()}`);
}

await fs.writeFile(output, Buffer.from(await res.arrayBuffer()));
console.log("Saved", output, {
  creditsCharged: res.headers.get("x-credits-charged"),
  width: res.headers.get("x-width"),
  height: res.headers.get("x-height"),
  taskId: res.headers.get("x-task-id"),
});
