"""Authenticated loopback queue. Jobs are pinned to a Studio session and never retried."""
from __future__ import annotations

from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import json
import secrets
import threading
import time
import uuid


@dataclass
class Job:
    session: str
    method: str
    arguments: dict
    expires: float
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    event: threading.Event = field(default_factory=threading.Event)
    result: object = None
    delivered: bool = False


class Bridge:
    def __init__(self, token=None, timeout=20):
        self.token = token or secrets.token_urlsafe(32)
        self.timeout = timeout
        self.lock = threading.RLock()
        self.sessions = {}
        self.jobs = {}

    def register(self, info):
        if not isinstance(info, dict) or not isinstance(info.get("name"), str) or len(info["name"]) > 200:
            raise ValueError("Invalid Studio registration")
        for key in ("place_id", "universe_id"):
            if type(info.get(key)) is not int or info[key] < 0:
                raise ValueError("Invalid Studio identity")
        with self.lock:
            now = time.monotonic()
            self.sessions = {k: v for k, v in self.sessions.items() if now - v["last_seen"] < 60}
            if len(self.sessions) >= 16:
                raise ValueError("Too many Studio sessions")
            sid = uuid.uuid4().hex
            self.sessions[sid] = {"session_id": sid, "name": info["name"], "place_id": info["place_id"], "universe_id": info["universe_id"], "last_seen": now, "edits_enabled": info.get("edits_enabled") is True}
            return {"session_id": sid}

    def listing(self):
        with self.lock:
            return [{k: v for k, v in s.items() if k != "last_seen"} for s in self.sessions.values() if time.monotonic() - s["last_seen"] < 10]

    def poll(self, sid, edits=False):
        with self.lock:
            if sid not in self.sessions:
                raise ValueError("Unknown Studio session; reconnect")
            self.sessions[sid]["last_seen"] = time.monotonic()
            self.sessions[sid]["edits_enabled"] = edits is True
            for job in self.jobs.values():
                if job.session == sid and not job.delivered and job.expires > time.monotonic():
                    job.delivered = True
                    return {"id": job.id, "method": job.method, "arguments": job.arguments, "place_id": self.sessions[sid]["place_id"], "universe_id": self.sessions[sid]["universe_id"]}
            return None

    def complete(self, sid, job_id, result):
        with self.lock:
            job = self.jobs.get(job_id)
            if not job or job.session != sid or not job.delivered or job.event.is_set() or job.expires <= time.monotonic():
                raise ValueError("Unknown, expired, duplicate or misrouted result")
            job.result = result
            job.event.set()

    def call(self, sid, method, arguments):
        with self.lock:
            session = self.sessions.get(sid)
            if not session or time.monotonic() - session["last_seen"] > 10:
                raise ValueError("Studio session is offline; connect the plugin and list sessions")
            if len(self.jobs) >= 32:
                raise ValueError("Studio queue is full")
            if method in ("patch_sound", "create_sound", "write_script") and not session["edits_enabled"]:
                raise ValueError("Enable edits in this Studio plugin before changing the place")
            job = Job(sid, method, arguments, time.monotonic() + self.timeout)
            self.jobs[job.id] = job
        try:
            if not job.event.wait(self.timeout):
                state = "may have executed; inspect before retrying" if job.delivered else "was not delivered and will not execute"
                raise ValueError(f"Studio request timed out: {state}")
            if not isinstance(job.result, dict) or not isinstance(job.result.get("ok"), bool):
                raise ValueError("Malformed Studio response")
            if not job.result["ok"]:
                raise ValueError(str(job.result.get("error", "Studio operation failed"))[:2000])
            return job.result.get("value")
        finally:
            with self.lock:
                self.jobs.pop(job.id, None)

    def start(self, port=44755):
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                self.connection.settimeout(5)
                try:
                    host = self.headers.get("Host", "").split(":")[0]
                    if host not in ("127.0.0.1", "localhost") or self.headers.get("Origin"):
                        return self.reply(403, {"error": "Only non-browser loopback clients are supported"})
                    authorization = self.headers.get("Authorization", "")
                    if not hmac.compare_digest(authorization.encode(), ("Bearer " + bridge.token).encode()):
                        return self.reply(401, {"error": "Pairing token required"})
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 0 < length <= 1024 * 1024 or self.headers.get("Transfer-Encoding"):
                        return self.reply(413, {"error": "Invalid request length"})
                    body = json.loads(self.rfile.read(length))
                    if not isinstance(body, dict):
                        raise ValueError("Expected a JSON object")
                    if self.path == "/register":
                        result = bridge.register(body)
                    elif self.path == "/poll":
                        result = {"job": bridge.poll(body["session_id"], body.get("edits_enabled"))}
                    elif self.path == "/result":
                        bridge.complete(body["session_id"], body["id"], body["result"])
                        result = {"accepted": True}
                    else:
                        return self.reply(404, {"error": "Unknown endpoint"})
                    self.reply(200, result)
                except (ValueError, KeyError, TypeError, TimeoutError):
                    self.reply(400, {"error": "Invalid or expired bridge request"})

            def reply(self, status, value):
                raw = json.dumps(value, allow_nan=False).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                try:
                    self.wfile.write(raw)
                except OSError:
                    pass

        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server
