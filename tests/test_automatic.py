import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from turnreceipt import build_codex_argv, bounded_lines, capture_run, main, resolve_windows_npm
from test_turnreceipt import start, finish, command, begin_command, events

ROOT = Path(__file__).resolve().parents[1]

def fake_process(lines, exit_code=0):
    raw = "\n".join(lines) + "\n"
    return [sys.executable, "-c",
            "import sys; sys.stdout.write(sys.argv[1]); sys.stderr.write('raw-private-diagnostic'); sys.exit(int(sys.argv[2]))",
            raw, str(exit_code)]

class AutomaticTests(unittest.TestCase):
    def setUp(self):
        self.passing = events(start(), begin_command(), command(), finish())

    def test_actual_child_success(self):
        report, code = capture_run(fake_process(self.passing), ["npm test"], require_start=True)
        self.assertEqual(code, 0)
        self.assertEqual(report["capture_status"], "completed")
        self.assertEqual(report["codex_exit_code"], 0)
        self.assertEqual(report["result"], "pass")
        self.assertNotIn("npm test", json.dumps(report))

    def test_child_failure_cannot_pass(self):
        report, code = capture_run(fake_process(self.passing, 7), ["npm test"])
        self.assertEqual(code, 3)
        self.assertEqual(report["result"], "not_verified")
        self.assertEqual(report["codex_exit_code"], 7)
        self.assertEqual(report["capture_status"], "child_failed")

    def test_child_failed_check(self):
        report, code = capture_run(fake_process(events(start(), command(4), finish())), ["npm test"])
        self.assertEqual(code, 1)
        self.assertEqual(report["checks"][0]["status"], "failed")

    def test_missing_check(self):
        report, code = capture_run(fake_process(self.passing), ["missing"])
        self.assertEqual(code, 1)
        self.assertEqual(report["checks"][0]["status"], "missing")

    def test_actual_child_stale(self):
        raw = (ROOT / "examples" / "stale.jsonl").read_text(encoding="utf-8").splitlines()
        report, code = capture_run(fake_process(raw), ["npm test"])
        self.assertEqual(code, 1)
        self.assertEqual(report["checks"][0]["status"], "stale_after_file_change")

    def test_invalid_json_never_verified(self):
        report, code = capture_run(fake_process(self.passing + ["not-json"]), ["npm test"])
        self.assertEqual(code, 1)
        self.assertFalse(report["trace_complete"])

    def test_non_unicode_stream(self):
        report, code = capture_run([sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'\\xff')"], ["npm test"])
        self.assertEqual(code, 2)
        self.assertEqual(report["capture_status"], "invalid_stream")

    def test_size_cap(self):
        with patch("turnreceipt.MAX_BYTES", 9), patch("turnreceipt.MAX_LINE", 10):
            report, code = capture_run(fake_process(["12345", "67890"]), ["npm test"])
        self.assertEqual(code, 2)
        self.assertEqual(report["capture_status"], "invalid_stream")

    def test_individual_line_cap(self):
        with patch("turnreceipt.MAX_LINE", 5):
            with self.assertRaises(ValueError):
                list(bounded_lines(io.BytesIO(b"1234567\n")))

    def test_launch_failure(self):
        with patch("turnreceipt.subprocess.Popen", side_effect=OSError("private-path")):
            report, code = capture_run(["not-used"], ["npm test"])
        self.assertEqual(code, 3)
        self.assertEqual(report["capture_status"], "launch_failed")
        self.assertNotIn("private-path", json.dumps(report))

    def test_process_interrupted(self):
        with patch("turnreceipt.subprocess.Popen", side_effect=KeyboardInterrupt):
            report, code = capture_run(["not-used"], ["npm test"])
        self.assertEqual(code, 130)
        self.assertEqual(report["result"], "not_verified")

    def test_prompt_one_argument(self):
        prompt = '--dangerous-looking & echo "literal"; $(not-shell)'
        argv = build_codex_argv("native binary", prompt, ["npm test"])
        self.assertEqual(argv[:-1], ["native binary", "exec", "--json", "--ephemeral", "--sandbox", "read-only", "--"])
        self.assertTrue(argv[-1].startswith(prompt + "\n"))
        self.assertIn("npm test", argv[-1])
        self.assertEqual(len(argv), 8)

    def test_explicit_edit_and_verify_only(self):
        argv = build_codex_argv("binary", "prompt", ["npm test"], True, True, False)
        self.assertEqual(argv, ["binary", "exec", "--json", "--ephemeral", "--sandbox",
                                "workspace-write", "--skip-git-repo-check", "--", "prompt"])

    def test_windows_native_path_from_npm(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shim = root / "codex.cmd"
            shim.write_text("simulated shim; never launched", encoding="utf-8")
            native = root / "node_modules" / "@openai" / "codex" / "node_modules" / "@openai" / "codex-win32-x64" / "vendor" / "x86_64-pc-windows-msvc" / "bin" / "codex.exe"
            native.parent.mkdir(parents=True)
            native.write_bytes(b"synthetic path fixture")
            self.assertEqual(resolve_windows_npm(shim, "AMD64"), str(native.resolve()))
            self.assertIsNone(resolve_windows_npm(shim, "ARM64"))

    def test_cli_config_json_and_privacy_cross_platform(self):
        out, err = io.StringIO(), io.StringIO()
        with patch("turnreceipt.resolve_codex", return_value="fake-codex"), \
             patch("turnreceipt.build_codex_argv", return_value=fake_process(self.passing)), \
             contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["run", "--expect", "npm test", "--json", "--", "private-prompt"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())["result"], "pass")
        self.assertNotIn("private-prompt", out.getvalue() + err.getvalue())
        self.assertNotIn("raw-private-diagnostic", out.getvalue() + err.getvalue())

    @unittest.skipIf(os.name == "nt", "POSIX shebang fixture; cross-platform subprocess coverage above")
    def test_real_cli_entrypoint_with_fixture_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "fake-codex"
            fixture = "\n".join(self.passing) + "\n"
            source = ("#!" + sys.executable + "\nimport sys\n"
                      "assert sys.argv[1:7] == ['exec', '--json', '--ephemeral', '--sandbox', 'read-only', '--']\n"
                      "assert len(sys.argv) == 8\n"
                      "assert sys.argv[7].startswith('--looks-like-flag & literal')\n"
                      "sys.stderr.write('raw private diagnostic')\n"
                      "sys.stdout.write(" + repr(fixture) + ")\n")
            binary.write_text(source, encoding="utf-8")
            binary.chmod(0o700)
            proc = subprocess.run([sys.executable, str(ROOT / "turnreceipt.py"), "run",
                                   "--codex", str(binary), "--expect", "npm test", "--json",
                                   "--", "--looks-like-flag & literal"], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            self.assertEqual(json.loads(proc.stdout)["result"], "pass")
            self.assertNotIn("raw private diagnostic", proc.stdout + proc.stderr)

if __name__ == "__main__":
    unittest.main()
