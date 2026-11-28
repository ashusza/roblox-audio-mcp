import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from roblox_audio_mcp.capture import record
from roblox_audio_mcp.server import App
from roblox_audio_mcp.bridge import Bridge


class CaptureTests(unittest.TestCase):
    def test_capture_requires_explicit_consent(self):
        with tempfile.TemporaryDirectory() as root:
            app = App(Bridge(), Path(root))
            with self.assertRaises(ValueError):
                app.call("audio_record", {"file": "test.wav", "seconds": 1, "capture_authorized": False})

    def test_capture_never_chooses_a_default_microphone(self):
        with patch.dict(os.environ, {"RAMCP_CAPTURE_DEVICE": "", "RAMCP_CAPTURE_BACKEND": ""}), patch("shutil.which", return_value="ffmpeg"), self.assertRaisesRegex(ValueError, "explicitly"):
            record(Path("test.wav"), 1)

    def test_capture_cannot_overwrite_existing_audio(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {"RAMCP_CAPTURE_DEVICE": "Test Loopback", "RAMCP_CAPTURE_BACKEND": "dshow"}), patch("shutil.which", return_value="ffmpeg"):
            path = Path(root) / "test.wav"
            path.write_bytes(b"preserve")
            with self.assertRaises(ValueError):
                record(path, 1)
            self.assertEqual(path.read_bytes(), b"preserve")
