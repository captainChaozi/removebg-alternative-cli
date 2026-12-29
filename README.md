# removebg-alternative-cli

**1-line drop-in replacement** for the shut-down **remove.bg API** (standalone site and self-serve API shut down **December 1, 2026**) powered by **[iLoveAIImg](https://iloveaiimg.com/api-docs)**'s pay-as-you-go background removal API.

```diff
- POST https://api.remove.bg/v1.0/removebg
+ POST https://iloveaiimg.com/api/v1.0/removebg
```

Keep `X-Api-Key`, `multipart/form-data` (`image_file` / `image_url` / `image_file_b64`), binary transparent PNG output, `Accept: application/json` (`result_b64`), and `GET /api/v1.0/account` — no monthly subscription, no expiring credits, automatic refunds on failed runs.

- **API Docs**: https://iloveaiimg.com/api-docs
- **Create API Key (`sk_...`)**: https://iloveaiimg.com/settings/apikeys
- **Web Background Remover**: https://iloveaiimg.com/free-remove-background
- **8 Browser-Local Zero-Upload Tools**: https://iloveaiimg.com/image-tools
- **Pricing**: https://iloveaiimg.com/pricing
- **OpenAPI 3.1 Spec**: [`openapi.json`](openapi.json) (import into Postman / RapidAPI / Insomnia)
- **n8n Import Template**: [`examples/n8n-removebg-workflow.json`](examples/n8n-removebg-workflow.json)
- **Remote MCP Server** (same `sk_...` key & shared balance): `io.github.captainChaozi/iloveaiimg-mcp` ([docs](https://iloveaiimg.com/mcp))

---

## Quick Start (Zero Dependencies)

Python 3.8+ standard library only — no `pip install` required.

```bash
# 1. Scan your repo for broken api.remove.bg references
python3 migrate_removebg.py scan ./your-project

# 2. Verify live REST v1.0 & MCP endpoints (no API key required)
python3 migrate_removebg.py check

# 3. Check shared credit balance (GET /api/v1.0/account)
export ILOVEAIIMG_API_KEY="sk_YOUR_KEY"
python3 migrate_removebg.py account

# 4. Remove background -> transparent PNG (11 credits, ~$0.039-$0.049)
python3 migrate_removebg.py cutout product.jpg -o product-transparent.png

# HTTPS URL or JSON result_b64 + safe retry Idempotency-Key
python3 migrate_removebg.py cutout https://example.com/product.jpg -o out.png --idempotency-key order-1042-main
python3 migrate_removebg.py cutout product.jpg --json -o out.png
```

---

## Language Examples (1-Line Swap)

- **cURL**: [`examples/curl.sh`](examples/curl.sh)
- **Python (`requests`)**: [`examples/remove_background.py`](examples/remove_background.py)
- **Node.js 18+ (`fetch` + `FormData`)**: [`examples/remove_background.mjs`](examples/remove_background.mjs)
- **PHP (`cURL`)**: [`examples/remove_background.php`](examples/remove_background.php)
- **n8n workflow JSON**: [`examples/n8n-removebg-workflow.json`](examples/n8n-removebg-workflow.json)

### cURL quick copy

```bash
curl -X POST "https://iloveaiimg.com/api/v1.0/removebg" \
  -H "X-Api-Key: YOUR_API_KEY" \
  -F "image_file=@input.jpg" \
  -F "size=auto" \
  -o output.png
```

---

## Honest Compatibility & Pricing

| Pack | Price | Credits | Cutouts (`11` cr/call) | Effective / PNG |
| --- | ---: | ---: | ---: | ---: |
| **Starter** | `$4.90` | `1,100` | `100` | `~$0.049` |
| **Creator** | `$12.90` | `3,400` | `309` | `~$0.042` |
| **Pro** | `$29.90` | `8,400` | `763` | `~$0.039` |

- **Supported**: `image_file` (multipart), `image_url` (public HTTPS, SSRF-checked), `image_file_b64`, `X-Api-Key` or `Authorization: Bearer`, `Accept: application/json` (`data.result_b64`), `Idempotency-Key`, default `size`/`type`/`type_level`/`format=auto|png`/`channels=rgba`, full-resolution transparent PNG on every call (no preview/full upsell).
- **Reliability**: Up to 45s synchronous wait, automatic **Ideogram → Bria** fallback, auto-refund on terminal failure, CORS `*` enabled, response headers `X-Credits-Charged`, `X-Width`, `X-Height`, `X-Task-Id`, `X-Image-Url`.
- **Unsupported (fail loudly with HTTP `400`)**: `bg_color`, `bg_image_*`, `crop=true`, `crop_margin`, `scale`, `position`, `roi`, `add_shadow=true`, `channels=alpha`, and non-PNG outputs (`jpg`, `webp`, `zip`).

---

## Tests

```bash
python3 -m unittest -v test_cli.py
```

## License

MIT — see [LICENSE](LICENSE).
