import json
import tempfile
import unittest
from pathlib import Path

import migrate_removebg as cli


class TestMigrateRemoveBgCLI(unittest.TestCase):
    def test_build_image_request_https_url(self):
        ct, body = cli.build_image_request("https://example.com/a.png")
        self.assertEqual(ct, "application/json")
        self.assertEqual(json.loads(body.decode("utf-8"))["image_url"], "https://example.com/a.png")

    def test_build_image_request_rejects_http(self):
        with self.assertRaises(ValueError):
            cli.build_image_request("http://example.com/a.png")

    def test_build_image_request_local_png_multipart(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sample.png"
            p.write_bytes(b"\x89PNG\r\n\x1a\nfake")
            ct, body = cli.build_image_request(str(p))
            self.assertTrue(ct.startswith("multipart/form-data; boundary="))
            self.assertIn(b'name="image_file"; filename="sample.png"', body)
            self.assertIn(b"Content-Type: image/png", body)
            self.assertIn(b"\x89PNG", body)

    def test_scan_directory_finds_legacy_refs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text('url = "https://api.remove.bg/v1.0/removebg"\nheaders = {"X-Api-Key": k}\n')
            (root / "clean.py").write_text('print("hello")\n')
            hits = cli.scan_directory(root)
            self.assertEqual(len(hits), 2)
            self.assertEqual(hits[0][0], "app.py")

    def test_parser_subcommands(self):
        parser = cli.build_parser()
        args = parser.parse_args(["cutout", "https://example.com/x.webp", "-o", "out.png", "--json", "--idempotency-key", "order-1042-main"])
        self.assertEqual(args.command, "cutout")
        self.assertEqual(args.output, "out.png")
        self.assertTrue(args.json)
        self.assertEqual(args.idempotency_key, "order-1042-main")

    def test_openapi_and_n8n_json_valid(self):
        root = Path(__file__).parent
        oa = json.loads((root / "openapi.json").read_text(encoding="utf-8"))
        self.assertEqual(oa["openapi"], "3.1.0")
        self.assertIn("/v1.0/removebg", oa["paths"])
        self.assertIn("/v1.0/account", oa["paths"])
        wf = json.loads((root / "examples/n8n-removebg-workflow.json").read_text(encoding="utf-8"))
        self.assertTrue(any(n["type"] == "n8n-nodes-base.httpRequest" for n in wf["nodes"]))


if __name__ == "__main__":
    unittest.main()
