from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from scenedetect import ContentDetector, open_video, SceneManager


def _metadata_from_probe(data: dict[str, Any]) -> dict[str, Any]:
    duration = float(data.get("format", {}).get("duration") or 0)
    streams = data.get("streams", [])
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not video_stream:
        raise ValueError("The uploaded file does not contain a video stream.")
    if duration <= 0:
        raise ValueError("Could not read the video duration. Check that the file is complete and playable.")
    width, height = video_stream.get("width"), video_stream.get("height")
    if not width or not height:
        raise ValueError("Could not read the video dimensions.")
    return {
        "duration_seconds": duration, "width": width, "height": height,
        "has_audio": any(s.get("codec_type") == "audio" for s in streams),
    }


def probe_video(path: Path) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe is required. Install FFmpeg and ensure ffprobe is on PATH.")
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration:stream=width,height,codec_type",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    return _metadata_from_probe(json.loads(result.stdout))


def detect_scenes(path: Path, threshold: float = 27.0, min_scene_seconds: float = 2.0) -> list[dict[str, float]]:
    """Detect visual scene boundaries locally. This is a baseline, not semantic AI."""
    video = open_video(str(path))
    manager = SceneManager()
    manager.add_detector(ContentDetector(threshold=threshold, min_scene_len=1))
    manager.detect_scenes(video)
    scenes = manager.get_scene_list()
    fps = float(video.frame_rate)
    min_frames = max(1, round(min_scene_seconds * fps))
    output: list[dict[str, float]] = []
    for start, end in scenes:
        start_frame, end_frame = start.get_frames(), end.get_frames()
        if end_frame - start_frame < min_frames:
            continue
        output.append({
            "start": round(start.get_seconds(), 3),
            "end": round(end.get_seconds(), 3),
            "duration": round(end.get_seconds() - start.get_seconds(), 3),
        })
    return output


def analyze_video(path: Path) -> dict[str, Any]:
    if not path.exists() or not path.is_file():
        raise FileNotFoundError("Source video does not exist.")
    metadata = probe_video(path)
    scenes = detect_scenes(path)
    # Rank longer, self-contained visual segments as initial candidates.
    # Speech/emotion ranking and Urdu transcription are separate pipeline stages.
    candidates = sorted(
        scenes,
        key=lambda s: min(s["duration"], 90.0) * (1.0 if s["duration"] >= 12 else 0.5),
        reverse=True,
    )[:20]
    return {
        "metadata": metadata,
        "scene_count": len(scenes),
        "scenes": scenes,
        "candidate_highlights": candidates,
        "analysis_note": "Scene detection only; downstream pipeline adds Urdu transcription and heuristic highlight ranking.",
    }
