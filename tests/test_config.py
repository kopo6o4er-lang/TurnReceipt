import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from turnreceipt import load_config, main

class ConfigTests(unittest.TestCase):
    def config(self, value):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "checks.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def test_valid(self):
        path = self.config({"checks": [{"name": "Tests", "command": "npm test"}]})
        self.assertEqual(load_config(path), (["Tests"], ["npm test"]))

    def test_unsafe_labels(self):
        for label in ("", "Test | injected", "<script>", "A\nB"):
            with self.subTest(label=label), self.assertRaises(ValueError):
                load_config(self.config({"checks": [{"name": label, "command": "npm test"}]}))

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            load_config(self.config({"checks": [{"name": "Tests", "command": "echo 1"},
                                               {"name": "Tests", "command": "echo 2"}]}))

    def test_empty_command(self):
        with self.assertRaises(ValueError):
            load_config(self.config({"checks": [{"name": "Tests", "command": " "}]}))

    def test_invalid_schema(self):
        for val in ([], {}, {"checks": []}, {"checks": [{"name": "Tests"}]}):
            with self.subTest(value=val), self.assertRaises(ValueError):
                load_config(self.config(val))

    def test_json_report(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["examples/passed.jsonl", "--config", "examples/checks.json", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())["checks"][0]["name"], "Unit tests")
        self.assertNotIn("npm test", out.getvalue())

    def test_markdown_report(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["examples/passed.jsonl", "--config", "examples/checks.json", "--markdown"])
        self.assertEqual(code, 0)
        self.assertIn("| Unit tests | passed |", out.getvalue())
        self.assertNotIn("npm test", out.getvalue())

    def test_negative_cli(self):
        path = self.config({"checks": [{"name": "Missing check", "command": "unknown-check"}]})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["examples/passed.jsonl", "--config", str(path), "--json"])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out.getvalue())["checks"][0]["status"], "missing")
