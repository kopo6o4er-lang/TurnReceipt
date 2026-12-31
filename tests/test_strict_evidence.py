import contextlib
import io
import json
import unittest
from turnreceipt import inspect, main
from test_turnreceipt import start, finish, command, begin_command, change, events

class StrictTests(unittest.TestCase):
    def test_requires_start(self):
        report=inspect(events(start(),command(),finish()),["npm test"],require_start=True)
        self.assertEqual(report["checks"][0]["status"],"missing_start")
        self.assertEqual(report["result"],"not_verified")

    def test_start_present(self):
        report=inspect(events(start(),begin_command(),command(),finish()),["npm test"],require_start=True)
        self.assertEqual(report["result"],"pass")

    def test_order(self):
        report=inspect(events(start(),command(text="lint",ident="a"),command(text="test",ident="b"),finish()),["lint","test"],ordered=True)
        self.assertEqual(report["result"],"pass")
        self.assertTrue(report["order_satisfied"])

    def test_wrong_order(self):
        report=inspect(events(start(),command(text="lint",ident="a"),command(text="test",ident="b"),finish()),["test","lint"],ordered=True)
        self.assertEqual(report["result"],"not_verified")
        self.assertFalse(report["order_satisfied"])

    def test_order_uses_latest(self):
        report=inspect(events(start(),command(text="lint",ident="a"),command(text="test",ident="b"),command(text="lint",ident="c"),finish()),["lint","test"],ordered=True)
        self.assertEqual(report["result"],"not_verified")

    def test_order_missing(self):
        report=inspect(events(start(),command(text="lint",ident="a"),finish()),["lint","test"],ordered=True)
        self.assertFalse(report["order_satisfied"])
        self.assertEqual(report["result"],"not_verified")

    def test_cli_strict(self):
        output=io.StringIO()
        with contextlib.redirect_stdout(output):
            result=main(["examples/passed.jsonl","--expect","npm test","--require-start","--ordered","--json"])
        report=json.loads(output.getvalue())
        self.assertEqual(result,0)
        self.assertTrue(report["order_satisfied"])
        self.assertTrue(report["require_start"])
