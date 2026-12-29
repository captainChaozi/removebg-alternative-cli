#!/usr/bin/env python3
"""Zero-dependency CLI to migrate from the shut-down remove.bg API (Dec 1, 2026)
to iLoveAIImg's pay-as-you-go background removal endpoint (Streamable HTTP MCP).

Works with Python 3.8+ standard library only (no pip install required).

Usage:
  python3 migrate_removebg.py check
  python3 migrate_removebg.py scan ./my-project
  ILOVEAIIMG_API_KEY=sk_... python3 migrate_removebg.py balance
  ILOVEAIIMG_API_KEY=sk_... python3 migrate_removebg.py estimate
  ILOVEAIIMG_API_KEY=sk_... python3 migrate_removebg.py cutout photo.jpg -o cutout.png
  ILOVEAIIMG_API_KEY=sk_... python3 migrate_removebg.py cutout https://example.com/item.jpg -o cutout.png
"""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ENDPOINT = os.environ.get("ILOVEAIIMG_MCP_URL", "https://iloveaiimg.com/api/mcp")
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB limit enforced by the API
SUPPORTED_MIMES = {"image/png", "image/jpeg", "image/webp"}
SCAN_EXTENSIONS = {".py", ".js", ".ts", ".mjs", ".cjs", ".jsx", ".tsx", ".php", ".rb", ".go", ".java", ".cs", ".sh", ".env", ".yml", ".yaml", ".json", ".toml"}
IGNORE_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next"}
LEGACY_PATTERNS = [
    ("api.remove.bg endpoint", re.compile(r"api\.remove\.bg", re.I)),
    ("remove.bg package/import", re.compile(r"\b(remove_bg|removebg|remove\.bg)\b", re.I)),
    ("remove.bg X-Api-Key header", re.compile(r"X-Api-Key", re.I)),
    ("REMOVE_BG env var", re.compile(r"REMOVE_?BG_(?:API_)?KEY", re.I)),
]


def _rpc(method: str, params: Optional[Dict[str, Any]] = None, api_key: Optional[str] = None, timeout: int = 45) -> Dict[str, Any]:
    payload = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4())[:8],
        "method": method,
        "params": params or {},
    }
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "User-Agent": "removebg-alternative-cli/1.0",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:600]
        raise RuntimeError(f"HTTP {exc.code} from {ENDPOINT}: {body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error calling {ENDPOINT}: {exc.reason}") from exc

    # Support both plain JSON and SSE ("data: {...}") responses.
    text = raw.strip()
    if text.startswith("data:") or "\ndata:" in text:
        data_lines = [line[5:].strip() for line in text.splitlines() if line.startswith("data:")]
        text = data_lines[-1] if data_lines else text
    parsed = json.loads(text)
    if "error" in parsed:
        err = parsed["error"]
        raise RuntimeError(f"MCP error {err.get('code')}: {err.get('message')}")
    return parsed.get("result", {})


def _call_tool(name: str, arguments: Dict[str, Any], api_key: str) -> Dict[str, Any]:
    result = _rpc("tools/call", {"name": name, "arguments": arguments}, api_key=api_key)
    if result.get("isError"):
        raise RuntimeError(f"Tool '{name}' failed: {json.dumps(result, ensure_ascii=False)[:600]}")
    if isinstance(result.get("structuredContent"), dict):
        return result["structuredContent"]
    for item in result.get("content", []):
        if item.get("type") == "text":
            txt = item.get("text", "")
            try:
                return json.loads(txt)
            except json.JSONDecodeError:
                return {"text": txt}
    return result


def build_image_arg(source: str) -> Dict[str, str]:
    """Convert a public HTTPS URL or local image path into the MCP `image` object."""
    if source.startswith("https://"):
        return {"image_url": source}
    if source.startswith("http://"):
        raise ValueError("image_url must use https:// (or pass a local file path instead)")

    path = Path(source).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"Image file not found: {path}")
    size = path.stat().st_size
    if size > MAX_IMAGE_BYTES:
        raise ValueError(f"Image exceeds 10 MB limit ({size:,} bytes): {path}")

    mime, _ = mimetypes.guess_type(path.name)
    if mime == "image/jpg":
        mime = "image/jpeg"
    if mime not in SUPPORTED_MIMES:
        raise ValueError(f"Unsupported image format '{mime}' (expected PNG, JPEG, or WebP)")

    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return {"data_url": f"data:{mime};base64,{encoded}"}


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


def _download_file(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "removebg-alternative-cli/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(resp.read())


def cmd_check(_args: argparse.Namespace) -> int:
    init = _rpc(
        "initialize",
        {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "removebg-alternative-cli", "version": "1.0.0"},
        },
    )
    tools = _rpc("tools/list", {})
    names = [t.get("name") for t in tools.get("tools", [])]
    print(json.dumps({
        "endpoint": ENDPOINT,
        "server": init.get("serverInfo"),
        "tools_count": len(names),
        "tools": names,
    }, indent=2, ensure_ascii=False))
    return 0


def cmd_scan(args: argparse.Namespace) -> int:
    root = Path(args.path).expanduser().resolve()
    hits = scan_directory(root)
    if not hits:
        print(f"No legacy remove.bg references found under {root}")
        return 0
    print(f"Found {len(hits)} legacy remove.bg reference(s) under {root}:\n")
    for rel, lineno, label, snippet in hits:
        print(f"  {rel}:{lineno}  [{label}]  {snippet}")
    print("\nNext steps:")
    print("  1. Create a pay-as-you-go API key at https://iloveaiimg.com/settings/apikeys")
    print("  2. Test cutout locally: ILOVEAIIMG_API_KEY=sk_... python3 migrate_removebg.py cutout photo.jpg -o out.png")
    print("  3. Or connect directly via MCP: https://iloveaiimg.com/mcp")
    return 0


def cmd_balance(args: argparse.Namespace) -> int:
    key = _require_key(args)
    res = _call_tool("get_account_balance", {}, key)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


def cmd_estimate(args: argparse.Namespace) -> int:
    key = _require_key(args)
    res = _call_tool("estimate_cost", {"operation": "remove_background"}, key)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


def cmd_cutout(args: argparse.Namespace) -> int:
    key = _require_key(args)
    image_obj = build_image_arg(args.source)
    call_args: Dict[str, Any] = {
        "image": image_obj,
        "wait_seconds": min(max(args.wait_seconds, 0), 15),
    }
    if args.idempotency_key:
        call_args["idempotency_key"] = args.idempotency_key

    data = _call_tool("remove_background", call_args, key)
    task_id = data.get("task_id") or data.get("taskId")
    status = str(data.get("status", "")).lower()
    image_url = data.get("image_url") or data.get("imageUrl")

    deadline = time.time() + args.timeout
    while not image_url and task_id and status not in {"failed", "error", "canceled", "cancelled"}:
        if time.time() >= deadline:
            raise RuntimeError(f"Timed out waiting for task {task_id} (last status: {status})")
        time.sleep(2.5)
        data = _call_tool("get_task_status", {"task_id": task_id}, key)
        status = str(data.get("status", "")).lower()
        image_url = data.get("image_url") or data.get("imageUrl")

    if status in {"failed", "error", "canceled", "cancelled"} or not image_url:
        raise RuntimeError(f"Background removal did not produce an image: {json.dumps(data, ensure_ascii=False)}")

    if args.output:
        out_path = Path(args.output).expanduser()
        _download_file(image_url, out_path)
        data["saved_to"] = str(out_path)

    print(json.dumps(data, indent=2, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Zero-dependency CLI to migrate from remove.bg API to iLoveAIImg pay-as-you-go background removal."
    )
    parser.add_argument("--api-key", help="iLoveAIImg API key (sk_...). Defaults to ILOVEAIIMG_API_KEY.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="Verify MCP endpoint handshake and live tool list (no API key needed).")
    p_check.set_defaults(func=cmd_check)

    p_scan = sub.add_parser("scan", help="Scan a local project for legacy api.remove.bg references.")
    p_scan.add_argument("path", nargs="?", default=".", help="Directory to scan (default: current directory).")
    p_scan.set_defaults(func=cmd_scan)

    p_bal = sub.add_parser("balance", help="Check available credit balance.")
    p_bal.set_defaults(func=cmd_balance)

    p_est = sub.add_parser("estimate", help="Estimate exact credit cost for remove_background.")
    p_est.set_defaults(func=cmd_estimate)

    p_cut = sub.add_parser("cutout", help="Remove background from a local file or HTTPS image URL.")
    p_cut.add_argument("source", help="Local PNG/JPEG/WebP path (<= 10 MB) or public https:// URL.")
    p_cut.add_argument("-o", "--output", help="Optional output file path to download the transparent PNG.")
    p_cut.add_argument("--wait-seconds", type=int, default=15, help="Initial server-side wait (0-15s, default 15).")
    p_cut.add_argument("--timeout", type=int, default=90, help="Max total poll timeout in seconds (default 90).")
    p_cut.add_argument("--idempotency-key", help="Optional 8-128 char idempotency key to prevent duplicate charges.")
    p_cut.set_defaults(func=cmd_cutout)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
