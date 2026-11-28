from concurrent.futures import ThreadPoolExecutor
import json
import threading
import time
import unittest
import urllib.error
import urllib.request

from roblox_audio_mcp.bridge import Bridge


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.bridge = Bridge(timeout=0.1)
        self.sid = self.bridge.register({"name": "Test only", "place_id": 1, "universe_id": 2})["session_id"]

    def test_edits_disabled_by_default(self):
        with self.assertRaisesRegex(ValueError, "Enable edits"):
            self.bridge.call(self.sid, "patch_sound", {})

    def test_undelivered_timeout_never_executes_later(self):
        with self.assertRaisesRegex(ValueError, "not delivered"):
            self.bridge.call(self.sid, "tree", {})
        self.assertIsNone(self.bridge.poll(self.sid))

    def test_correct_session_receives_and_completes_job(self):
        self.bridge.timeout = 2
        other = self.bridge.register({"name": "Other", "place_id": 3, "universe_id": 4})["session_id"]
        with ThreadPoolExecutor() as executor:
            pending = executor.submit(self.bridge.call, self.sid, "tree", {"path": []})
            job = None
            for _ in range(100):
                job = self.bridge.poll(self.sid)
                if job:
                    break
                time.sleep(0.001)
            self.assertIsNotNone(job)
            self.assertEqual(job["place_id"], 1)
            self.assertIsNone(self.bridge.poll(other))
            with self.assertRaises(ValueError):
                self.bridge.complete(other, job["id"], {"ok": True})
            self.bridge.complete(self.sid, job["id"], {"ok": True, "value": {"items": []}})
            self.assertEqual(pending.result(), {"items": []})

    def test_delivered_timeout_reports_uncertainty_and_rejects_late_reply(self):
        with ThreadPoolExecutor() as executor:
            pending = executor.submit(self.bridge.call, self.sid, "tree", {})
            job = None
            for _ in range(100):
                job = self.bridge.poll(self.sid)
                if job:
                    break
                time.sleep(0.001)
            with self.assertRaisesRegex(ValueError, "may have executed"):
                pending.result()
            with self.assertRaises(ValueError):
                self.bridge.complete(self.sid, job["id"], {"ok": True})

    def test_http_auth_origin_and_host(self):
        server = self.bridge.start(0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}/register"
        body = json.dumps({"name": "Test", "place_id": 1, "universe_id": 2}).encode()
        variants = [({}, 401), ({"Authorization": "Bearer " + self.bridge.token, "Origin": "https://evil.example"}, 403), ({"Authorization": "Bearer " + self.bridge.token, "Host": "evil.example"}, 403)]
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for headers, expected in variants:
            with self.subTest(headers=list(headers)), self.assertRaises(urllib.error.HTTPError) as caught:
                opener.open(urllib.request.Request(url, data=body, headers=headers))
            self.assertEqual(caught.exception.code, expected)
        response = opener.open(urllib.request.Request(url, data=body, headers={"Authorization": "Bearer " + self.bridge.token}))
        self.assertIn("session_id", json.load(response))

    def test_stale_and_missing_sessions_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "offline"):
            self.bridge.call("missing", "tree", {})
        self.bridge.sessions[self.sid]["last_seen"] -= 11
        self.assertEqual(self.bridge.listing(), [])
