import contextlib
import io
import json
import unittest
from turnreceipt import inspect, html_report, main
from test_turnreceipt import start, finish, command, begin_command, events

class ReportTests(unittest.TestCase):
    def test_offline_html(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["examples/passed.jsonl", "--config", "examples/checks.json", "--html"])
        self.assertEqual(code, 0)
        self.assertIn("Evidence verified", out.getvalue())
        self.assertIn("Unit tests", out.getvalue())
        self.assertNotIn("npm test", out.getvalue())
        self.assertNotIn("<script", out.getvalue())
        self.assertNotIn("http://", out.getvalue())
        self.assertNotIn("https://", out.getvalue())

    def test_escaped_label(self):
        report = inspect(events(start(), command(), finish()), ["npm test"])
        report["checks"][0]["name"] = '<script>alert(1)</script>'
        html = html_report(report)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_duplicate_completion(self):
        report = inspect(events(start(), command(), command(), finish()), ["npm test"])
        self.assertEqual(report["result"], "not_verified")

    def test_reused_started_id(self):
        report = inspect(events(start(), command(), begin_command(), command(), finish()), ["npm test"])
        self.assertEqual(report["result"], "not_verified")

    def test_empty_expectations_fail(self):
        report = inspect(events(start(), finish()), [])
        self.assertEqual(report["result"], "not_verified")

    def test_failed_report_label(self):
        report = inspect(events(start(), command(1), finish()), ["npm test"])
        self.assertIn("Evidence not verified", html_report(report))

if __name__ == "__main__":
    unittest.main()
