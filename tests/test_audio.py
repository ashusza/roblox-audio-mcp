import io
import math
from pathlib import Path
import struct
import tempfile
import unittest
import wave

from roblox_audio_mcp.audio import measure, measure_wav, media_path, read_audio


def wav_file(path, values, channels=1, width=2, rate=8000):
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(width)
        wav.setframerate(rate)
        if width == 1:
            raw = bytes(values)
        else:
            raw = b"".join(v.to_bytes(width, "little", signed=True) for v in values)
        wav.writeframes(raw)


class AudioTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "test.wav"

    def test_known_sine_rms_and_peak(self):
        wav_file(self.path, [round(16384 * math.sin(2 * math.pi * 1000 * i / 8000)) for i in range(8000)])
        result = measure(self.path)
        self.assertAlmostEqual(result["peak_dbfs"], -6.021, places=2)
        self.assertAlmostEqual(result["rms_dbfs"], -9.031, places=2)
        self.assertEqual(result["duration_seconds"], 1)
        self.assertFalse(result["listened"])
        self.assertEqual(len(result["source"]["sha256"]), 64)

    def test_silence_is_finite_json_and_no_fake_quality(self):
        wav_file(self.path, [0] * 8000)
        result = measure(self.path)
        self.assertIsNone(result["rms_dbfs"])
        self.assertEqual(result["near_silence_fraction"], 1)
        self.assertNotIn("suitability", result)

    def test_stereo_opposite_phase_does_not_cancel(self):
        wav_file(self.path, [16384, -16384] * 8000, channels=2)
        result = measure(self.path)
        self.assertAlmostEqual(result["rms_dbfs"], -6.021, places=2)
        self.assertEqual(result["boundary_jump"], 0)

    def test_unsigned_8bit_silence(self):
        wav_file(self.path, [128] * 8000, width=1)
        self.assertEqual(measure(self.path)["near_silence_fraction"], 1)

    def test_24bit_full_scale_is_detected(self):
        wav_file(self.path, [8388607] * 80, width=3)
        self.assertEqual(measure(self.path)["near_full_scale_samples"], 80)

    def test_traversal_and_absolute_paths_rejected(self):
        for name in ("../secret.wav", str(self.path.resolve()), "notes.txt", ""):
            with self.subTest(name=name), self.assertRaises(ValueError):
                media_path(self.root, name)

    def test_corrupt_header_rejected(self):
        self.path.write_bytes(b"not audio")
        with self.assertRaises(ValueError):
            read_audio(self.path)

    def test_truncated_data_rejected(self):
        wav_file(self.path, [1] * 80)
        self.path.write_bytes(self.path.read_bytes()[:-4])
        with self.assertRaises(ValueError):
            measure_wav(self.path)

    def test_leading_silence_duration(self):
        wav_file(self.path, [0] * 4000 + [10000] * 4000)
        self.assertEqual(measure(self.path)["leading_silence_seconds"], 0.5)
