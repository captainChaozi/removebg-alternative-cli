import tempfile
import unittest
from pathlib import Path

import migrate_removebg as cli


class TestMigrateRemoveBgCLI(unittest.TestCase):
    def test_build_image_arg_url_validation(self):
        self.assertEqual(
            cli.build_image_arg("https://example.com/a.png"),
            {"image_url": "https://example.com/a.png"},
        )
        with self.assertRaises(ValueError):
            cli.build_image_arg("http://example.com/a.png")

    def test_build_image_arg_local_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sample.png"
            p.write_bytes(b"\x89PNG\r\n\x1a\nfake")
            out = cli.build_image_arg(str(p))
            self.assertIn("data_url", out)
            self.assertTrue(out["data_url"].startswith("data:image/png;base64,"))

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
        args = parser.parse_args(["cutout", "https://example.com/x.webp", "-o", "out.png", "--wait-seconds", "10"])
        self.assertEqual(args.command, "cutout")
        self.assertEqual(args.output, "out.png")
        self.assertEqual(args.wait_seconds, 10)


if __name__ == "__main__":
    unittest.main()
