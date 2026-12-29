#!/usr/bin/env python3
"""Zero-dependency CLI to migrate off the shut-down remove.bg API (Dec 1, 2026)
to iLoveAIImg's drop-in remove.bg-compatible REST API (v1.0).

Uses Python 3.8+ standard library only (no pip install required).

Usage:
  python3 migrate_removebg.py check
  python3 migrate_removebg.py scan ./my-project
  ILOVEAIIMG_API_KEY=sk_... python3 migrate_removebg.py account
  ILOVEAIIMG_API_KEY=sk_... python3 migrate_removebg.py cutout photo.jpg -o out.png
  ILOVEAIIMG_API_KEY=sk_... python3 migrate_removebg.py cutout https://example.com/item.jpg -o out.png
  ILOVEAIIMG_API_KEY=sk_... python3 migrate_removebg.py cutout photo.jpg --json
"""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import re
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

API_BASE = os.environ.get("ILOVEAIIMG_API_BASE", "https://iloveaiimg.com/api").rstrip("/")
REMOVEBG_URL = f"{API_BASE}/v1.0/removebg"
ACCOUNT_URL = f"{API_BASE}/v1.0/account"
MCP_URL = f"{API_BASE}/mcp"

MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB / 40 MP limit
SUPPORTED_MIMES = {"image/png", "image/jpeg", "image/webp"}
SCAN_EXTENSIONS = {
    ".py", ".js", ".ts", ".mjs", ".cjs", ".jsx", ".tsx",
    ".php", ".rb", ".go", ".java", ".cs", ".sh", ".env",
    ".yml", ".yaml", ".json", ".toml",
}
IGNORE_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next"}
LEGACY_PATTERNS = [
    ("api.remove.bg endpoint", re.compile(r"api\.remove\.bg", re.I)),
    ("remove.bg package/import", re.compile(r"\b(remove_bg|removebg|remove\.bg)\b", re.I)),
    ("remove.bg X-Api-Key header", re.compile(r"X-Api-Key", re.I)),
    ("REMOVE_BG env var", re.compile(r"REMOVE_?BG_(?:API_)?KEY", re.I)),
]


def encode_multipart(fields: Dict[str, str], file_field: str, filename: str, mime: str, data: bytes) -> Tuple[str, bytes]:
    """Build a standard multipart/form-data payload using stdlib only."""
    boundary = f"----iLoveAIImg{uuid.uuid4().hex}"
    chunks: List[bytes] = []
    for k, v in fields.items():
        chunks.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{k}"\r\n\r\n'
            f"{v}\r\n".encode("utf-8")
        )
    safe_name = filename.replace('"', "")
    chunks.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{file_field}"; filename="{safe_name}"\r\n'
        f"Content-Type: {mime}\r\n\r\n".encode("utf-8")
        + data
        + b"\r\n"
    )
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return f"multipart/form-data; boundary={boundary}", b"".join(chunks)


def build_image_request(source: str, size: str = "auto") -> Tuple[str, bytes]:
    """Return (Content-Type, body_bytes) for either a local file or public HTTPS URL."""
    if source.startswith("https://"):
        body = json.dumps({"image_url": source, "size": size}).encode("utf-8")
        return "application/json", body
    if source.startswith("http://"):
        raise ValueError("image_url must use https:// (or pass a local file path instead)")

    path = Path(source).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"Image file not found: {path}")
    file_size = path.stat().st_size
    if file_size > MAX_IMAGE_BYTES:
        raise ValueError(f"Image exceeds 10 MB limit ({file_size:,} bytes): {path}")

    mime, _ = mimetypes.guess_type(path.name)
    if mime == "image/jpg":
        mime = "image/jpeg"
    if mime not in SUPPORTED_MIMES:
        raise ValueError(f"Unsupported image format '{mime}' (expected PNG, JPEG, or WebP)")

    return encode_multipart({"size": size}, "image_file", path.name, mime, path.read_bytes())


def scan_directory(root: Path) -> List[Tuple[str, int, str, str]]:
    """Find legacy remove.bg references inside a codebase."""
    hits: List[Tuple[str, int, str, str]] = []
    if not root.exists():
        raise FileNotFoundError(f"Directory not found: {root}")
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in sorted(dirnames) if d not in IGNORE_DIRS]
        for fname in sorted(filenames):
            fpath = Path(dirpath) / fname
            if fpath.suffix.lower() not in SCAN_EXTENSIONS and fname not in {".env", "Dockerfile"}:
                continue
            try:
                content = fpath.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            rel = str(fpath.relative_to(root))
            for lineno, line in enumerate(content.splitlines(), start=1):
                for label, pattern in LEGACY_PATTERNS:
                    if pattern.search(line):
                        hits.append((rel, lineno, label, line.strip()[:120]))
                        break
    return hits


def _require_key(args: argparse.Namespace) -> str:
    key = args.api_key or os.environ.get("ILOVEAIIMG_API_KEY", "").strip()
    if not key:
        raise SystemExit(
            "Missing API key. Create one at https://iloveaiimg.com/settings/apikeys "
            "and pass --api-key or set ILOVEAIIMG_API_KEY=sk_..."
        )
    return key


def _http_call(url: str, method: str = "GET", headers: Optional[Dict[str, str]] = None, data: Optional[bytes] = None, timeout: int = 60) -> Tuple[int, Dict[str, str], bytes]:
    hdrs = {"User-Agent": "removebg-alternative-cli/2.0"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, {k.lower(): v for k, v in exc.headers.items()}, exc.read()


def cmd_check(_args: argparse.Namespace) -> int:
    # 1. Probe drop-in REST endpoints without an API key (expect HTTP 401 JSON errors[])
    rb_status, _, rb_body = _http_call(REMOVEBG_URL, method="POST", timeout=20)
    ac_status, _, ac_body = _http_call(ACCOUNT_URL, method="GET", timeout=20)

    def _parse_json_safe(raw: bytes) -> Any:
        try:
            return json.loads(raw.decode("utf-8", errors="replace"))
        except Exception:
            return raw.decode("utf-8", errors="replace")[:300]

    # 2. Optional MCP initialize handshake check
    mcp_payload = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "removebg-alternative-cli", "version": "2.0.0"},
        },
    }).encode("utf-8")
    mcp_status, _, mcp_body = _http_call(
        MCP_URL,
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream"},
        data=mcp_payload,
        timeout=20,
    )

    out = {
        "rest_removebg": {
            "url": REMOVEBG_URL,
            "unauth_status": rb_status,
            "ok_expect_401": rb_status == 401,
            "body": _parse_json_safe(rb_body),
        },
        "rest_account": {
            "url": ACCOUNT_URL,
            "unauth_status": ac_status,
            "ok_expect_401": ac_status == 401,
            "body": _parse_json_safe(ac_body),
        },
        "mcp_endpoint": {
            "url": MCP_URL,
            "status": mcp_status,
            "server": ((_parse_json_safe(mcp_body) or {}).get("result") or {}).get("serverInfo") if mcp_status == 200 else None,
        },
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if (rb_status == 401 and ac_status == 401) else 1


def cmd_scan(args: argparse.Namespace) -> int:
    root = Path(args.path).expanduser().resolve()
    hits = scan_directory(root)
    if not hits:
        print(f"No legacy remove.bg references found under {root}")
        return 0
    print(f"Found {len(hits)} legacy remove.bg reference(s) under {root}:\n")
    for rel, lineno, label, snippet in hits:
        print(f"  {rel}:{lineno}  [{label}]  {snippet}")
    print("\n1-line migration:")
    print("  Replace: https://api.remove.bg/v1.0/removebg")
    print("  With:    https://iloveaiimg.com/api/v1.0/removebg")
    print("  Key:     https://iloveaiimg.com/settings/apikeys (pass via X-Api-Key: sk_...)")
    print("  Docs:    https://iloveaiimg.com/api-docs")
    return 0


def cmd_account(args: argparse.Namespace) -> int:
    key = _require_key(args)
    status, _, raw = _http_call(ACCOUNT_URL, method="GET", headers={"X-Api-Key": key}, timeout=30)
    text = raw.decode("utf-8", errors="replace")
    try:
        print(json.dumps(json.loads(text), indent=2, ensure_ascii=False))
    except json.JSONDecodeError:
        print(text)
    return 0 if 200 <= status < 300 else 1


def cmd_cutout(args: argparse.Namespace) -> int:
    key = _require_key(args)
    content_type, body = build_image_request(args.source, size=args.size)
    headers = {
        "X-Api-Key": key,
        "Content-Type": content_type,
        "Accept": "application/json" if args.json else "image/png",
    }
    if args.idempotency_key:
        headers["Idempotency-Key"] = args.idempotency_key

    status, resp_headers, raw = _http_call(REMOVEBG_URL, method="POST", headers=headers, data=body, timeout=args.timeout)
    if status < 200 or status >= 300:
        err_text = raw.decode("utf-8", errors="replace")
        sys.stderr.write(f"HTTP {status} from {REMOVEBG_URL}: {err_text}\n")
        if "x-task-id" in resp_headers:
            sys.stderr.write(f"X-Task-Id: {resp_headers['x-task-id']}\n")
        return 1

    meta = {
        "status": status,
        "credits_charged": resp_headers.get("x-credits-charged"),
        "width": resp_headers.get("x-width"),
        "height": resp_headers.get("x-height"),
        "task_id": resp_headers.get("x-task-id"),
        "image_url": resp_headers.get("x-image-url"),
    }

    if args.json:
        payload = json.loads(raw.decode("utf-8", errors="replace"))
        if args.output and (payload.get("data") or {}).get("result_b64"):
            out_path = Path(args.output).expanduser()
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(base64.b64decode(payload["data"]["result_b64"]))
            meta["saved_to"] = str(out_path)
            payload["data"]["result_b64"] = f"<written {out_path.stat().st_size} bytes to {out_path}>"
        print(json.dumps({"headers": meta, "body": payload}, indent=2, ensure_ascii=False))
        return 0

    if args.output:
        out_path = Path(args.output).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(raw)
        meta["saved_to"] = str(out_path)
        meta["bytes"] = len(raw)
    else:
        meta["bytes"] = len(raw)
        meta["note"] = "Pass -o output.png to save the transparent PNG bytes."

    print(json.dumps(meta, indent=2, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Zero-dependency CLI & scanner for the drop-in remove.bg-compatible REST API (iLoveAIImg v1.0)."
    )
    parser.add_argument("--api-key", help="iLoveAIImg API key (sk_...). Defaults to ILOVEAIIMG_API_KEY.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="Verify REST v1.0 & MCP endpoints without an API key.")
    p_check.set_defaults(func=cmd_check)

    p_scan = sub.add_parser("scan", help="Scan a local project for legacy api.remove.bg references.")
    p_scan.add_argument("path", nargs="?", default=".", help="Directory to scan (default: current directory).")
    p_scan.set_defaults(func=cmd_scan)

    p_acc = sub.add_parser("account", aliases=["balance"], help="Check shared credit balance via GET /api/v1.0/account.")
    p_acc.set_defaults(func=cmd_account)

    p_cut = sub.add_parser("cutout", help="Remove background via POST /api/v1.0/removebg.")
    p_cut.add_argument("source", help="Local PNG/JPEG/WebP path (<= 10 MB) or public https:// URL.")
    p_cut.add_argument("-o", "--output", help="Output path for the transparent PNG.")
    p_cut.add_argument("--size", default="auto", help="remove.bg size hint (always returns full-res PNG).")
    p_cut.add_argument("--json", action="store_true", help="Request Accept: application/json (result_b64 response).")
    p_cut.add_argument("--timeout", type=int, default=60, help="HTTP timeout in seconds (default 60; server waits up to 45s).")
    p_cut.add_argument("--idempotency-key", help="Optional 8-128 char Idempotency-Key header to prevent duplicate charges.")
    p_cut.set_defaults(func=cmd_cutout)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
