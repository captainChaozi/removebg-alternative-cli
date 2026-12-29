// Zero-dependency Node.js 18+ example for iLoveAIImg background removal (Streamable HTTP MCP)
// Usage: ILOVEAIIMG_API_KEY=sk_... node examples/remove_background.mjs https://example.com/product.jpg

const ENDPOINT = "https://iloveaiimg.com/api/mcp";
const apiKey = process.env.ILOVEAIIMG_API_KEY;
const imageUrl = process.argv[2];

if (!apiKey || !imageUrl) {
  console.error("Usage: ILOVEAIIMG_API_KEY=sk_... node examples/remove_background.mjs https://example.com/item.jpg");
  process.exit(1);
}

async function callTool(name, args) {
  const res = await fetch(ENDPOINT, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json, text/event-stream",
      Authorization: `Bearer ${apiKey}`,
    },
    body: JSON.stringify({
      jsonrpc: "2.0",
      id: Date.now(),
      method: "tools/call",
      params: { name, arguments: args },
    }),
  });
  const json = await res.json();
  if (json.error) throw new Error(`MCP error ${json.error.code}: ${json.error.message}`);
  const result = json.result;
  if (result.structuredContent) return result.structuredContent;
  const text = result.content?.find((c) => c.type === "text")?.text;
  return text ? JSON.parse(text) : result;
}

const estimate = await callTool("estimate_cost", { operation: "remove_background" });
console.log("Estimated credits:", estimate);

let job = await callTool("remove_background", {
  image: { image_url: imageUrl },
  wait_seconds: 15,
});

while (!job.image_url && job.task_id && !["failed", "error"].includes(String(job.status).toLowerCase())) {
  await new Promise((r) => setTimeout(r, 2500));
  job = await callTool("get_task_status", { task_id: job.task_id });
}

console.log("Result:", job);
