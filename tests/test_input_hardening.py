import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from turnreceipt import inspect, main, load_config
from test_turnreceipt import start, finish, command, events

class BadInputTests(unittest.TestCase):
    def test_duplicate_json_field(self):
        trace = ['{"type":"turn.started"}', '{"type":"item.completed","item":{"id":"c","type":"command_execution","command":"npm test","exit_code":1,"exit_code":0,"status":"completed"}}','{"type":"turn.completed"}']
        self.assertEqual(inspect(trace,["npm test"])["result"],"not_verified")
    def test_nan_rejected(self):
        trace=events(start(),command(),finish())+['{"type":"thread.started","data":NaN}']
        self.assertEqual(inspect(trace,["npm test"])["result"],"not_verified")
    def test_nested_input(self):
        trace=events(start(),command(),finish())+['{"type":"thing","payload":'+'['*2000+'0'+']'*2000+'}']
        self.assertEqual(inspect(trace,["npm test"])["result"],"not_verified")
    def test_bom_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"bom.jsonl"
            p.write_text("\n".join(events(start(),command(),finish())),encoding="utf-8-sig")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main([str(p),"--expect","npm test"]),0)
    def test_directory_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main([tmp,"--expect","npm test"]),2)
    def test_duplicate_config_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"config"
            p.write_text('{"checks":[],"checks":[{"name":"Tests","command":"npm test"}]}',encoding="utf-8")
            with self.assertRaises(ValueError):
                load_config(p)
