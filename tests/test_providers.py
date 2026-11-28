import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from roblox_audio_mcp import providers
from tests.test_audio import wav_file


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "audio.wav"
        wav_file(self.path, [0] * 80)
        self.env = patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "test-model", "ROBLOX_API_KEY": "test-key", "ELEVENLABS_API_KEY": "test-key"})
        self.env.start()
        self.addCleanup(self.env.stop)

    def review(self):
        return {"audible_description": "Silence", "suitability": "uncertain", "confidence": 0.8, "reasons": ["No audible event"], "suggested_changes": [], "timestamps": [], "limitations": ["No gameplay capture"]}

    def payload(self, review):
        return json.dumps({"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps(review)}]}}]}).encode()

    def test_listening_sends_audio_not_filename(self):
        with patch.object(providers, "request", return_value=self.payload(self.review())) as request:
            result = providers.listen(self.path, "A quiet forest ambience")
        body = json.loads(request.call_args.kwargs["data"])
        self.assertIn("inlineData", body["contents"][0]["parts"][1])
        self.assertNotIn(self.path.name, body["contents"][0]["parts"][0]["text"])
        self.assertTrue(result["listened"])
        self.assertFalse(result["in_game_verified"])

    def test_blocked_and_invalid_reviews_do_not_claim_listening(self):
        for raw in (b'{}', self.payload({}), self.payload({**self.review(), "confidence": 8})):
            with patch.object(providers, "request", return_value=raw), self.assertRaises(ValueError):
                providers.listen(self.path, "A quiet forest ambience")

    def test_missing_model_does_not_fallback_to_name(self):
        with patch.dict(os.environ, {"GEMINI_MODEL": ""}), self.assertRaisesRegex(ValueError, "GEMINI_MODEL"):
            providers.listen(self.path, "A quiet forest ambience")

    def test_evidence_hash_describes_submitted_bytes_even_if_file_changes(self):
        import hashlib
        expected = hashlib.sha256(self.path.read_bytes()).hexdigest()
        def response(*args, **kwargs):
            wav_file(self.path, [100] * 80)
            return self.payload(self.review())
        with patch.object(providers, "request", side_effect=response):
            result = providers.listen(self.path, "A quiet forest ambience")
        self.assertEqual(result["source"]["sha256"], expected)

    def test_generation_checks_audio_and_does_not_overwrite(self):
        target = self.path.with_suffix(".mp3")
        with patch.object(providers, "request", return_value=b"not audio"), self.assertRaises(ValueError):
            providers.generate(target, "A sci-fi robot footstep", 2)
        self.assertFalse(target.exists())
        target.write_bytes(b"existing")
        with self.assertRaises(ValueError):
            providers.generate(target, "A sci-fi robot footstep", 2)
        self.assertEqual(target.read_bytes(), b"existing")

    def test_upload_uses_creator_not_game_id_and_reports_pending(self):
        with patch.object(providers, "request", return_value=b'{"path":"operations/abc"}') as request:
            result = providers.upload(self.path, "Test", "group", "123")
        body = request.call_args.kwargs["data"]
        self.assertIn(b'"groupId": "123"', body)
        self.assertIn(b'"assetType": "Audio"', body)
        self.assertFalse(result["playable_verified"])

    def test_operation_urls_are_not_arbitrary(self):
        for value in ("../admin", "https://evil.example", "abc?token=secret"):
            with self.assertRaises(ValueError):
                providers.upload_status(value)

    def test_download_rejects_non_cdn_destinations(self):
        for url in ("http://c0.rbxcdn.com/a", "https://127.0.0.1/a", "https://rbxcdn.com.evil.example/a", "https://user:pass@c0.rbxcdn.com/a"):
            with self.subTest(url=url), patch.object(providers, "request", return_value=json.dumps({"location": url}).encode()) as request, self.assertRaises(ValueError):
                providers.download_audio(self.path.parent, "123")
            self.assertEqual(request.call_count, 1)

    def test_download_does_not_send_key_to_cdn(self):
        raw = self.path.read_bytes()
        with patch.object(providers, "request", side_effect=[b'{"location":"https://c0.rbxcdn.com/audio"}', raw]) as request:
            result = providers.download_audio(self.path.parent, "123")
        self.assertEqual(request.call_args_list[1].kwargs, {})
        self.assertEqual((self.path.parent / result["file"]).read_bytes(), raw)
        self.assertFalse(result["listened"])
