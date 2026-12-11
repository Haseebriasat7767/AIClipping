from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from worker.analysis import analyze_video
from worker.audio import analyze_audio_energy, audio_energy_score
from worker.render import make_thumbnail, render_vertical_clip
from worker.transcription import transcribe_urdu

# Transparent baseline ranking terms. This is not a claim of human-level semantic understanding.
HOOK_TERMS = ("کیوں", "کیسے", "کیا", "نہیں", "محبت", "قتل", "راز", "سچ", "دھوکہ", "قسم", "واپس", "انتظار", "کیونکہ")


def _score_candidate(scene: dict[str, float], transcript: list[dict[str, Any]], audio_windows: list[dict[str, Any]]) -> tuple[float, str]:
    start, end = scene["start"], scene["end"]
    text = " ".join(s["text"] for s in transcript if s["start"] < end and s["end"] > start)
    words = text.split()
    hook_hits = sum(text.count(term) for term in HOOK_TERMS)
    speech_density = min(len(words) / max(scene["duration"], 1), 3.0)
    duration_fit = 1.0 if 15 <= scene["duration"] <= 75 else 0.55
    energy = audio_energy_score(start, end, audio_windows)
    score = duration_fit * 2 + min(speech_density, 2) + min(hook_hits, 4) * 0.6 + energy
    reason = "Urdu dialogue, hook words and audio-energy signals" if text else "Visual scene and audio-energy signals"
    return round(score, 3), reason


def _srt_stamp(seconds: float) -> str:
    millis = max(0, round(seconds * 1000))
    hours, remainder = divmod(millis, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, ms = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"


def _write_clip_srt(segments: list[dict[str, Any]], start: float, end: float, output: Path) -> None:
    rows = []
    for segment in segments:
        left, right = max(start, segment["start"]), min(end, segment["end"])
        if right > left:
            rows.append((left - start, right - start, segment["text"]))
    with output.open("w", encoding="utf-8-sig") as handle:
        for index, (left, right, text) in enumerate(rows, 1):
            handle.write(f"{index}\n{_srt_stamp(left)} --> {_srt_stamp(right)}\n{text}\n\n")


def process_video(source: Path, job_dir: Path, max_clips: int = 5, min_seconds: int = 15, max_seconds: int = 75, progress_callback=None) -> dict[str, Any]:
    def report(progress: int, stage: str) -> None:
        if progress_callback:
            progress_callback(progress, stage)

    job_dir.mkdir(parents=True, exist_ok=True)
    report(8, "scene_analysis")
    analysis = analyze_video(source)
    report(28, "urdu_transcription")
    if analysis["metadata"].get("has_audio", True):
        transcription = transcribe_urdu(
            source, job_dir / "transcript",
            model_size=os.getenv("WHISPER_MODEL_SIZE", "small"),
            device=os.getenv("WHISPER_DEVICE", "cpu"),
        )
    else:
        subtitle_dir = job_dir / "transcript"
        subtitle_dir.mkdir(parents=True, exist_ok=True)
        empty_srt = subtitle_dir / "urdu_subtitles.srt"
        empty_srt.write_text("", encoding="utf-8-sig")
        transcription = {
            "language": "und", "language_probability": 0.0,
            "segments": [], "srt_path": str(empty_srt), "segment_count": 0,
        }
    transcript = transcription["segments"]
    report(52, "audio_analysis")
    audio_windows = analyze_audio_energy(source)
    report(62, "highlight_ranking")

    candidates = []
    scenes = analysis["scenes"]
    if not scenes and analysis["metadata"]["duration_seconds"] >= min_seconds:
        total = analysis["metadata"]["duration_seconds"]
        fallback_window = min(max_seconds, total)
        fallback_stride = max(min_seconds, int(fallback_window * 0.65))
        scenes = [
            {"start": float(start), "end": float(min(total, start + fallback_window)),
             "duration": float(min(fallback_window, total - start))}
            for start in range(0, max(1, int(total - min_seconds) + 1), fallback_stride)
        ]
    for scene in scenes:
        duration = scene["duration"]
        if duration < min_seconds:
            continue
        # Split long uninterrupted scenes into overlapping candidate windows.
        window = min(max_seconds, duration)
        stride = max(min_seconds, int(window * 0.65))
        starts = [scene["start"]]
        while starts[-1] + window < scene["end"] - 1:
            next_start = starts[-1] + stride
            if next_start + min_seconds > scene["end"]:
                break
            starts.append(next_start)
        for clip_start in starts:
            clip_end = min(scene["end"], clip_start + window)
            adjusted = {"start": clip_start, "end": clip_end, "duration": round(clip_end - clip_start, 3)}
            if adjusted["duration"] < min_seconds:
                continue
            score, reason = _score_candidate(adjusted, transcript, audio_windows)
            candidates.append({**adjusted, "score": score, "reason": reason})
    candidates.sort(key=lambda item: item["score"], reverse=True)

    outputs = []
    selected = candidates[:max_clips]
    for index, candidate in enumerate(selected, 1):
        report(65 + int(30 * (index - 1) / max(len(selected), 1)), f"rendering_clip_{index}_of_{len(selected)}")
        clip_name = f"clip_{index:02}.mp4"
        clip_path = job_dir / clip_name
        clip_srt = job_dir / f"clip_{index:02}.srt"
        _write_clip_srt(transcript, candidate["start"], candidate["end"], clip_srt)
        render_vertical_clip(source, candidate["start"], candidate["end"], clip_path, clip_srt)
        thumb_path = job_dir / f"clip_{index:02}_thumbnail.jpg"
        make_thumbnail(clip_path, min(3.0, candidate["duration"] / 3), thumb_path)
        outputs.append({
            "clip_id": index,
            "filename": clip_name,
            "thumbnail": thumb_path.name,
            "start": candidate["start"],
            "end": candidate["end"],
            "duration": candidate["duration"],
            "score": candidate["score"],
            "reason": candidate["reason"],
        })
    report(97, "saving_results")
    result = {
        "source": source.name,
        "metadata": analysis["metadata"],
        "scene_count": analysis["scene_count"],
        "transcription": {
            "language": transcription["language"],
            "language_probability": transcription["language_probability"],
            "segment_count": transcription["segment_count"],
            "subtitle_file": "transcript/urdu_subtitles.srt",
        },
        "clips": outputs,
        "notes": [
            "All processing ran locally with open-source tools; no external AI inference API was called.",
            "Highlight ranking is a local heuristic using scene boundaries, Urdu speech density, Urdu hook words and audio energy; it is not a trained semantic model.",
            "The full source frame is centered over a blurred 9:16 background to help preserve on-screen branding; review each preview before publishing.",
        ],
    }
    (job_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
