"""Local audio evidence. Measurements are NOT perceptual listening judgments."""
from __future__ import annotations

import hashlib
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import wave

MAX_BYTES = 20 * 1024 * 1024
MIMES = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".flac": "audio/flac"}


def media_path(root: Path, name: str) -> Path:
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError("Use a relative filename inside the configured media directory")
    root = root.resolve()
    path = (root / name).resolve()
    if not path.is_relative_to(root) or path == root:
        raise ValueError("Path escapes the media directory")
    if path.suffix.lower() not in MIMES:
        raise ValueError("Supported audio files: WAV, MP3, OGG, FLAC")
    return path


def read_audio(path: Path, max_bytes=MAX_BYTES) -> bytes:
    with path.open("rb") as stream:
        data = stream.read(max_bytes + 1)
    if not data or len(data) > max_bytes:
        raise ValueError("Audio is empty or exceeds the size limit")
    ext = path.suffix.lower()
    signatures = {
        ".wav": data[:4] == b"RIFF" and data[8:12] == b"WAVE",
        ".flac": data[:4] == b"fLaC",
        ".ogg": data[:4] == b"OggS",
        ".mp3": data[:3] == b"ID3" or (len(data) > 1 and data[0] == 255 and data[1] & 224 == 224),
    }
    if not signatures.get(ext, False):
        raise ValueError("Audio header does not match the file extension")
    return data


def evidence(path: Path) -> dict:
    data = read_audio(path)
    return evidence_bytes(data, path.suffix.lower())


def evidence_bytes(data: bytes, extension: str) -> dict:
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "mime_type": MIMES[extension]}


def _db(value: float):
    return round(20 * math.log10(value), 3) if value else None


def measure_wav(path: Path, max_bytes=MAX_BYTES) -> dict:
    """Stream interleaved PCM; retain per-channel boundaries to avoid phase cancellation."""
    read_audio(path, max_bytes)
    with wave.open(str(path), "rb") as wav:
        channels, width, rate, frames = wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getnframes()
        if channels not in (1, 2) or width not in (1, 2, 3, 4) or not 1 <= rate <= 192000:
            raise ValueError("Measurements support mono/stereo integer PCM WAV (8/16/24/32-bit)")
        if not frames or frames / rate > 420:
            raise ValueError("Audio must be longer than zero and at most 420 seconds")
        count = clipped = silent = 0
        peak = total = squares = 0.0
        first, last = None, None
        leading = trailing = 0
        started = False
        waveform = []
        while raw := wav.readframes(4096):
            if len(raw) % (width * channels):
                raise ValueError("Truncated PCM frame")
            values = []
            for i in range(0, len(raw), width):
                value = raw[i] - 128 if width == 1 else int.from_bytes(raw[i:i + width], "little", signed=True)
                values.append(value / (2 ** (width * 8 - 1)))
            if first is None:
                first = values[:channels]
            last = values[-channels:]
            for i in range(0, len(values), channels):
                quiet = max(abs(v) for v in values[i:i + channels]) < 0.001
                if quiet:
                    silent += 1
                    trailing += 1
                    if not started:
                        leading += 1
                else:
                    started, trailing = True, 0
            peak = max(peak, max(map(abs, values)))
            total += sum(values)
            squares += sum(v * v for v in values)
            clipped += sum(abs(v) >= 0.999 for v in values)
            count += len(values)
            waveform.append(round(max(map(abs, values)), 5))
        if count != frames * channels:
            raise ValueError("WAV header length does not match available audio frames")
    jump = max(abs(a - b) for a, b in zip(first, last))
    flags = []
    if clipped:
        flags.append("Near-full-scale samples: inspect for clipping (not proof of distortion)")
    if leading / rate > 0.25:
        flags.append("More than 250 ms of leading near-silence")
    if jump > 0.1:
        flags.append("Large boundary discontinuity: inspect if this is intended to loop")
    stride = max(1, math.ceil(len(waveform) / 256))
    return {
        "evidence_type": "signal_measurement", "listened": False,
        "duration_seconds": round(frames / rate, 6), "sample_rate": rate,
        "channels": channels, "bits_per_sample": width * 8,
        "peak_dbfs": _db(peak), "rms_dbfs": _db(math.sqrt(squares / count)),
        "dc_offset": round(total / count, 6), "near_full_scale_samples": clipped,
        "near_silence_fraction": round(silent / frames, 6),
        "leading_silence_seconds": round(leading / rate, 6),
        "trailing_silence_seconds": round(trailing / rate, 6),
        "boundary_jump": round(jump, 6),
        "peak_envelope": [max(waveform[i:i + stride]) for i in range(0, len(waveform), stride)],
        "flags": flags, "limitations": "RMS is not LUFS. Boundary jump does not prove a seamless or bad loop. No genre-quality verdict is inferred.",
    }


def measure(path: Path) -> dict:
    source = evidence(path)
    if path.suffix.lower() == ".wav":
        try:
            return {**measure_wav(path), "source": source}
        except wave.Error:
            pass
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise ValueError("Install FFmpeg for compressed/float audio measurements, or provide integer PCM WAV. Audio listening accepts compressed files directly.")
    with tempfile.TemporaryDirectory(prefix="ramcp-") as directory:
        target = Path(directory) / "decoded.wav"
        run = subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-i", str(path), "-t", "421", "-vn", "-ac", "2", "-ar", "16000", "-c:a", "pcm_s16le", str(target)], capture_output=True, timeout=60)
        if run.returncode:
            raise ValueError("FFmpeg could not decode this audio file")
        return {**measure_wav(target, max_bytes=64 * 1024 * 1024), "source": source, "measurement_conversion": "16 kHz stereo PCM; values describe the decoded conversion"}


def write_new(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
