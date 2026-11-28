import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from roblox_audio_mcp.bridge import Bridge
from roblox_audio_mcp.server import App, TOOLS, run_stdio, validate


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = App(Bridge(), Path(self.temp.name))

    def exchange(self, messages):
        source = io.StringIO("\n".join(json.dumps(m) for m in messages))
        target = io.StringIO()
        run_stdio(self.app, source, target)
        return [json.loads(line) for line in target.getvalue().splitlines()]

    def init(self):
        return [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "clientInfo": {"name": "test", "version": "1"}, "capabilities": {}}}, {"jsonrpc": "2.0", "method": "notifications/initialized"}]

    def test_handshake_tools_and_real_call(self):
        result = self.exchange(self.init() + [{"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "bridge_status"}}])
        by_id = {r["id"]: r for r in result}
        self.assertEqual(by_id[1]["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual(len(by_id[2]["result"]["tools"]), len(TOOLS))
        status = json.loads(by_id[3]["result"]["content"][0]["text"])
        self.assertEqual(status["transport"], "stdio")
        self.assertNotIn("token", status)

    def test_uninitialized_client_rejected(self):
        self.assertIn("error", self.exchange([{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}])[0])

    def test_unknown_tool_is_tool_error(self):
        result = self.exchange(self.init() + [{"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "unknown"}}])
        self.assertTrue(result[-1]["result"]["isError"])

    def test_arguments_validated_before_remote_actions(self):
        for name, args in (("audio_generate", {"file": "a.mp3", "prompt": "Robot footstep", "duration": -1}), ("audio_measure", {"file": "a.wav", "extra": True}), ("studio_tree", {"path": []}), ("roblox_upload_audio", {"file": "a.wav", "name": "a", "creator_type": "user", "creator_id": "12", "rights_confirmed": False})):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.app.call(name, args)

    def test_malformed_json_does_not_crash_server(self):
        target = io.StringIO()
        run_stdio(self.app, io.StringIO('bad\n{"jsonrpc":"2.0","id":2,"method":"ping"}\n'), target)
        replies = [json.loads(v) for v in target.getvalue().splitlines()]
        self.assertEqual(replies[0]["error"]["code"], -32700)
        self.assertEqual(replies[1]["result"], {})

    def test_real_subprocess_stdout_is_only_protocol(self):
        token = Path(self.temp.name) / "token.txt"
        messages = self.init() + [{"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
        run = subprocess.run([sys.executable, "-m", "roblox_audio_mcp", "--port", "0", "--media-dir", self.temp.name, "--pairing-file", str(token)], input="\n".join(json.dumps(m) for m in messages) + "\n", capture_output=True, text=True, timeout=10)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(len([json.loads(v) for v in run.stdout.splitlines()]), 2)
        self.assertFalse(token.exists())
