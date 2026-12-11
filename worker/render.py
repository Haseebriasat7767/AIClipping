from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def _run(command: list[str]) -> None:
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError((result.stderr or "FFmpeg failed")[-4000:])


def _escape_filter_path(path: Path) -> str:
    """Escape a filesystem path for use inside a quoted FFmpeg filter option."""
    value = str(path.resolve()).replace("\\", "\\\\")
    for char in (":", "'", ",", "[", "]"):
        value = value.replace(char, "\\" + char)
    return value


def render_vertical_clip(
    source: Path, start: float, end: float, output: Path,
    subtitles: Path | None = None, width: int = 1080, height: int = 1920,
) -> Path:
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg is required and must be available on PATH.")
    if start < 0 or end <= start:
        raise ValueError("Clip end must be greater than clip start.")
    output.parent.mkdir(parents=True, exist_ok=True)

    # Blurred background fills 9:16 while the complete original frame remains visible in front.
    # This is safer for preserving source banners/logos than cropping a landscape episode.
    video_filter = (
        f"[0:v]split=2[bg][fg];"
        f"[bg]scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},boxblur=24:12[blur];"
        f"[fg]scale={width}:{height}:force_original_aspect_ratio=decrease[fit];"
        f"[blur][fit]overlay=(W-w)/2:(H-h)/2"
    )
    if subtitles and subtitles.exists():
        escaped = _escape_filter_path(subtitles)
        video_filter += (
            f",subtitles='{escaped}':"
            "force_style='FontSize=42,Outline=3,Shadow=1,Alignment=2,MarginV=120'"
        )
    video_filter += "[vout]"

    command = [
        "ffmpeg", "-y", "-ss", str(start), "-i", str(source), "-t", str(end-start),
        "-filter_complex", video_filter, "-map", "[vout]", "-map", "0:a?",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(output),
    ]
    _run(command)
    return output


def make_thumbnail(source: Path, at_seconds: float, output: Path) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    _run(["ffmpeg", "-y", "-ss", str(max(0, at_seconds)), "-i", str(source),
          "-frames:v", "1", "-q:v", "2", str(output)])
    return output
