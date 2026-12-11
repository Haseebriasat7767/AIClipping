from __future__ import annotations

import math
import shutil
import subprocess
from array import array
from pathlib import Path
from typing import Any


def analyze_audio_energy(video_path: Path, sample_rate: int = 8000) -> list[dict[str, float]]:
    """Stream mono audio through FFmpeg and calculate one-second normalized RMS windows."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return []
    command = [
        ffmpeg, "-v", "error", "-i", str(video_path), "-vn",
        "-ac", "1", "-ar", str(sample_rate), "-f", "s16le", "pipe:1",
    ]
    try:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if process.stdout is None:
            return []
        bytes_per_window = sample_rate * 2
        pending = b""
        windows: list[dict[str, float]] = []
        second = 0
        while True:
            chunk = process.stdout.read(bytes_per_window)
            if not chunk:
                break
            pending += chunk
            while len(pending) >= bytes_per_window:
                raw, pending = pending[:bytes_per_window], pending[bytes_per_window:]
                samples = array("h")
                samples.frombytes(raw)
                rms = math.sqrt(sum(value * value for value in samples) / len(samples)) / 32768
                windows.append({"start": float(second), "end": float(second + 1), "rms": rms})
                second += 1
        if len(pending) >= 2:
            pending = pending[:len(pending) - (len(pending) % 2)]
            samples = array("h")
            samples.frombytes(pending)
            if samples:
                rms = math.sqrt(sum(value * value for value in samples) / len(samples)) / 32768
                windows.append({"start": float(second), "end": second + len(samples) / sample_rate, "rms": rms})
        error = process.communicate()[1]
        if process.returncode != 0:
            return []
        return windows
    except (OSError, ValueError, ZeroDivisionError):
        return []


def audio_energy_score(start: float, end: float, windows: list[dict[str, Any]]) -> float:
    values = [float(item["rms"]) for item in windows if item["start"] < end and item["end"] > start]
    if not values:
        return 0.0
    mean = sum(values) / len(values)
    peak = max(values)
    # Keep this deliberately modest: loudness is a supporting signal, not the sole highlight criterion.
    return round(min(mean * 5.0, 1.0) + min(peak * 1.5, 0.75), 3)
