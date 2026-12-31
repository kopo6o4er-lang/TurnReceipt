import json
import unittest
from turnreceipt import inspect, normalize


def events(*items):
    return [json.dumps(item) for item in items]


def start():
    return {"type": "turn.started"}


def finish():
    return {"type": "turn.completed"}


def command(code=0, text="npm test", ident="item_1"):
    return {"type": "item.completed", "item": {"id": ident, "type": "command_execution",
            "command": text, "exit_code": code, "status": "completed" if code == 0 else "failed"}}


def begin_command(text="npm test", ident="item_1"):
    return {"type": "item.started", "item": {"id": ident, "type": "command_execution",
            "command": text, "status": "in_progress"}}


def change():
    return {"type": "item.completed", "item": {"id": "change1", "type": "file_change"}}


class EvidenceTests(unittest.TestCase):
    def verify(self, *items, expected=("npm test",)):
        return inspect(events(*items), expected)

    def test_passing(self):
        self.assertEqual(self.verify(start(), command(), finish())["result"], "pass")

    def test_failed(self):
        self.assertEqual(self.verify(start(), command(1), finish())["checks"][0]["status"], "failed")

    def test_missing(self):
        self.assertEqual(self.verify(start(), finish())["checks"][0]["status"], "missing")

    def test_command_mention_not_execution(self):
        item = {"type": "item.completed", "item": {"id": "m", "type": "agent_message", "text": "npm test passed"}}
        self.assertEqual(self.verify(start(), item, finish())["result"], "not_verified")

    def test_echo_is_not_test(self):
        self.assertEqual(self.verify(start(), command(text="echo npm test"), finish())["result"], "not_verified")

    def test_shell_wrapper(self):
        self.assertEqual(normalize("/bin/bash -lc 'npm test'"), "npm test")
        self.assertEqual(self.verify(start(), command(text="/bin/bash -lc 'npm test'"), finish())["result"], "pass")

    def test_later_failed_overrides_pass(self):
        self.assertEqual(self.verify(start(), command(), command(1, ident="item_2"), finish())["result"], "not_verified")

    def test_changes_after_test(self):
        self.assertEqual(self.verify(start(), command(), change(), finish())["checks"][0]["status"], "stale_after_file_change")

    def test_test_after_change(self):
        self.assertEqual(self.verify(start(), change(), begin_command(), command(), finish())["result"], "pass")

    def test_overlap_with_change(self):
        self.assertEqual(self.verify(start(), begin_command(), change(), command(), finish())["checks"][0]["status"], "stale_after_file_change")

    def test_no_start_after_change(self):
        self.assertEqual(self.verify(start(), change(), command(), finish())["result"], "not_verified")

    def test_interrupted(self):
        self.assertFalse(self.verify(start(), command())["trace_complete"])

    def test_malformed(self):
        result = inspect(events(start(), command()) + ["not-json"] + events(finish()), ["npm test"])
        self.assertEqual(result["result"], "not_verified")

    def test_last_turn(self):
        self.assertEqual(self.verify(start(), command(), finish(), start(), finish())["result"], "not_verified")

    def test_two_commands(self):
        self.assertEqual(self.verify(start(), command(), command(text="python -m unittest", ident="item_2"),
                                     finish(), expected=("npm test", "python -m unittest"))["result"], "pass")

    def test_pending_command(self):
        pending = {"type": "item.started", "item": {"id": "running", "type": "command_execution", "command": "npm test"}}
        self.assertFalse(self.verify(start(), pending, finish())["trace_complete"])

    def test_privacy(self):
        secret = "SECRET_STRING_XYZ"
        trace = self.verify(start(), command(text=secret), finish(), expected=(secret,))
        self.assertNotIn(secret, json.dumps(trace))

    def test_boolean_exit_code_rejected(self):
        self.assertEqual(self.verify(start(), command(False), finish())["result"], "not_verified")


if __name__ == "__main__":
    unittest.main()
