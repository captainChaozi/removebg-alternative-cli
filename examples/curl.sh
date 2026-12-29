#!/usr/bin/env bash
set -euo pipefail

# 1. Verify handshake (no API key required)
curl -sS -X POST "https://iloveaiimg.com/api/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"curl-check","version":"1.0"}}}'
echo ""

# 2. Remove background (requires ILOVEAIIMG_API_KEY)
if [[ -n "${ILOVEAIIMG_API_KEY:-}" && -n "${1:-}" ]]; then
  curl -sS -X POST "https://iloveaiimg.com/api/mcp" \
    -H "Content-Type: application/json" \
    -H "Accept: application/json, text/event-stream" \
    -H "Authorization: Bearer ${ILOVEAIIMG_API_KEY}" \
    -d "{\"jsonrpc\":\"2.0\",\"id\":2,\"method\":\"tools/call\",\"params\":{\"name\":\"remove_background\",\"arguments\":{\"image\":{\"image_url\":\"$1\"},\"wait_seconds\":15}}}"
  echo ""
fi
