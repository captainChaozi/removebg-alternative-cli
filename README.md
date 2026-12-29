# removebg-alternative-cli

Zero-dependency migration helper & CLI for developers moving off the **remove.bg** API (standalone site and self-serve API shut down **December 1, 2026**) to **[iLoveAIImg](https://iloveaiimg.com/free-remove-background)**'s pay-as-you-go background removal endpoint.

No monthly subscription. No expiring credits. Automatic refunds on failed runs.

- **Web UI (no code needed)**: https://iloveaiimg.com/free-remove-background
- **Browser-local zero-upload tools** (resize / crop / compress / convert): https://iloveaiimg.com/image-tools
- **Hosted MCP / API Endpoint**: `POST https://iloveaiimg.com/api/mcp`
- **API Keys & Setup Docs**: https://iloveaiimg.com/mcp
- **Pricing**: https://iloveaiimg.com/pricing (`$4.90` one-time / `1,100` never-expiring credits; `11` credits ≈ `$0.05` per transparent PNG)
- **Official MCP Registry**: `io.github.captainChaozi/iloveaiimg-mcp`

> **Honest note**: This is **not** a fake drop-in `X-Api-Key` clone of `api.remove.bg`. It uses the standard Streamable HTTP MCP (JSON-RPC 2.0) protocol with `Authorization: Bearer sk_...` so the exact same balance works across your scripts, web app, and AI coding agents (Claude Code, Cursor, Codex, ChatGPT).

---

## Quick Start (Zero Dependencies)

Requires Python 3.8+ (standard library only — no `pip install`).

### 1. Scan your repo for broken `remove.bg` calls

```bash
python3 migrate_removebg.py scan ./your-project
```

### 2. Verify live endpoint handshake (no API key needed)

```bash
python3 migrate_removebg.py check
```

### 3. Check exact cost and remove a background

Create an API key (`sk_...`) at https://iloveaiimg.com/settings/apikeys, then:

```bash
export ILOVEAIIMG_API_KEY="sk_YOUR_KEY"

# Preview server-side credit quote before spending
python3 migrate_removebg.py estimate

# Cut out a local PNG / JPEG / WebP (max 10 MB) and save transparent PNG
python3 migrate_removebg.py cutout product.jpg -o product-transparent.png

# Or pass a public HTTPS image URL
python3 migrate_removebg.py cutout https://example.com/product.jpg -o out.png

# Safe retries without double-charging
python3 migrate_removebg.py cutout product.jpg -o out.png --idempotency-key order-1042-main
```

---

## Before vs After Migration

### Before (`api.remove.bg` — shut down Dec 1, 2026)

```python
import requests

resp = requests.post(
    "https://api.remove.bg/v1.0/removebg",
    files={"image_file": open("product.jpg", "rb")},
    data={"size": "auto"},
    headers={"X-Api-Key": REMOVE_BG_KEY},
)
open("out.png", "wb").write(resp.content)
```

### After (iLoveAIImg — `migrate_removebg.py`)

```bash
ILOVEAIIMG_API_KEY=sk_... python3 migrate_removebg.py cutout product.jpg -o out.png
```

Or copy the minimal **Node.js 18+** snippet in [`examples/remove_background.mjs`](examples/remove_background.mjs) or **cURL** example in [`examples/curl.sh`](examples/curl.sh).

---

## Why Teams Move Here Instead of Monthly Subscriptions

| Item | iLoveAIImg |
| --- | --- |
| Pricing model | One-time packs from `$4.90` / `1,100` credits (no monthly plan) |
| Credit expiration | Never expire |
| Cost per transparent PNG | `11` credits (`~$0.05`) |
| Upfront quote | Call `estimate_cost` before spending |
| Failed tasks | Auto-refunded automatically |
| Local resize/compress | 8 browser-local zero-upload tools (`/image-tools`) |
| Agent compatibility | Native Streamable HTTP MCP (`io.github.captainChaozi/iloveaiimg-mcp`) |

---

## Tests

```bash
python3 -m unittest -v test_cli.py
```

## License

MIT — see [LICENSE](LICENSE).
