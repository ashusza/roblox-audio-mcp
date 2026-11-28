"""Opt-in audio capture from a configured FFmpeg input, never an implicit microphone."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from .audio import evidence, read_audio, write_new


def record(path: Path, seconds: float):
    ffmpeg = shutil.which("ffmpeg")
    backend = os.environ.get("RAMCP_CAPTURE_BACKEND")
    device = os.environ.get("RAMCP_CAPTURE_DEVICE")
    if not ffmpeg or backend not in ("dshow", "pulse", "avfoundation") or not device:
        raise ValueError("Configure FFmpeg, RAMCP_CAPTURE_BACKEND (dshow/pulse/avfoundation), and RAMCP_CAPTURE_DEVICE explicitly. Prefer an application-isolated loopback device, not a microphone.")
    if path.suffix.lower() != ".wav" or path.exists() or not 1 <= seconds <= 60:
        raise ValueError("Use a new WAV filename and a duration from 1 to 60 seconds")
    path.parent.mkdir(parents=True, exist_ok=True)
    # Argument array, no shell; device name is controlled by the local owner, not tool input.
    source = "audio=" + device if backend == "dshow" else device
    try:
        with tempfile.TemporaryDirectory(prefix="ramcp-capture-") as directory:
            temporary = Path(directory) / "capture.wav"
            command = [ffmpeg, "-nostdin", "-v", "error", "-n", "-f", backend, "-i", source, "-t", str(seconds), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(temporary)]
            result = subprocess.run(command, capture_output=True, timeout=seconds + 15)
            if result.returncode:
                raise ValueError("Audio capture failed. Check the configured recording/loopback device.")
            write_new(path, read_audio(temporary))
        return {"file": path.name, "source": evidence(path), "evidence_type": "recording", "listened": False, "capture_backend": backend, "note": "May include other applications if the selected input is not isolated. Review with audio_listen and describe the actual capture context."}
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError("Audio capture could not complete") from None
