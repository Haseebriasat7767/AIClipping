from __future__ import annotations

import re
from pathlib import Path
from typing import Any

_MODEL = None


def _model(model_size: str = "small", device: str = "auto"):
    global _MODEL
    if _MODEL is None:
        from faster_whisper import WhisperModel
        compute = "float16" if device == "cuda" else "int8"
        _MODEL = WhisperModel(model_size, device=device, compute_type=compute)
    return _MODEL


def transcribe_urdu(video_path: Path, output_dir: Path, model_size: str = "small", device: str = "cpu") -> dict[str, Any]:
    """Run Faster-Whisper locally. The model is downloaded on first use, then cached."""
    output_dir.mkdir(parents=True, exist_ok=True)
    model = _model(model_size=model_size, device=device)
    segments, info = model.transcribe(
        str(video_path), language="ur", task="transcribe",
        vad_filter=True, beam_size=5, word_timestamps=False,
    )
    rows = []
    for segment in segments:
        text = re.sub(r"\s+", " ", segment.text).strip()
        if text:
            rows.append({"start": float(segment.start), "end": float(segment.end), "text": text})
    srt_path = output_dir / "urdu_subtitles.srt"
    with srt_path.open("w", encoding="utf-8-sig") as handle:
        for index, row in enumerate(rows, 1):
            handle.write(f"{index}\n{_stamp(row['start'])} --> {_stamp(row['end'])}\n{row['text']}\n\n")
    return {
        "language": info.language,
        "language_probability": float(info.language_probability),
        "segments": rows,
        "srt_path": str(srt_path),
        "segment_count": len(rows),
    }


def _stamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"
