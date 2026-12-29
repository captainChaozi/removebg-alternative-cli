#!/usr/bin/env bash
set -euo pipefail

# 1. Verify live endpoints without an API key (expects HTTP 401 JSON errors[])
curl -sS -w "\nHTTP %{http_code}\n" -X POST "https://iloveaiimg.com/api/v1.0/removebg"
curl -sS -w "\nHTTP %{http_code}\n" "https://iloveaiimg.com/api/v1.0/account"

# 2. Check credit balance (requires ILOVEAIIMG_API_KEY=sk_...)
if [[ -n "${ILOVEAIIMG_API_KEY:-}" ]]; then
  echo "--- Account ---"
  curl -sS "https://iloveaiimg.com/api/v1.0/account" \
    -H "X-Api-Key: ${ILOVEAIIMG_API_KEY}"
  echo ""
fi

# 3. Cut out local file -> transparent PNG
if [[ -n "${ILOVEAIIMG_API_KEY:-}" && -n "${1:-}" ]]; then
  OUT="${2:-output.png}"
  curl -sS -X POST "https://iloveaiimg.com/api/v1.0/removebg" \
    -H "X-Api-Key: ${ILOVEAIIMG_API_KEY}" \
    -F "image_file=@$1" \
    -F "size=auto" \
    -o "$OUT" \
    -D - | head -n 20
  echo "Saved $OUT"
fi
