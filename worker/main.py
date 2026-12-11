from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from dotenv import load_dotenv
from pydantic import BaseModel, HttpUrl

from worker.pipeline import process_video

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
UPLOADS = DATA / "uploads"
OUTPUTS = ROOT / "outputs"
load_dotenv(ROOT.parent / ".env")
for folder in (UPLOADS, OUTPUTS):
    folder.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="AIClipping Local Worker", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("AICLIPPING_ALLOWED_ORIGINS", "http://localhost:3000").split(","),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class UrlJob(BaseModel):
    url: HttpUrl


class ProcessOptions(BaseModel):
    max_clips: int = 5
    min_seconds: int = 15
    max_seconds: int = 75


def _source_for(job_id: str) -> Path:
    if not job_id.isalnum() or len(job_id) != 32:
        raise HTTPException(status_code=400, detail="Invalid job ID.")
    candidates = list(UPLOADS.glob(f"{job_id}.*"))
    if not candidates:
        raise HTTPException(status_code=404, detail="Uploaded source not found.")
    return candidates[0]


def _state_path(job_id: str) -> Path:
    return OUTPUTS / job_id / "status.json"


def _write_state(job_id: str, payload: dict[str, Any]) -> None:
    folder = OUTPUTS / job_id
    folder.mkdir(parents=True, exist_ok=True)
    _state_path(job_id).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _run_job(job_id: str, options: ProcessOptions) -> None:
    try:
        _write_state(job_id, {"job_id": job_id, "status": "processing", "progress": 5, "stage": "analysis"})
        source = _source_for(job_id)
        def update_progress(progress: int, stage: str) -> None:
            _write_state(job_id, {
                "job_id": job_id, "status": "processing",
                "progress": progress, "stage": stage,
            })

        result = process_video(
            source, OUTPUTS / job_id,
            max_clips=max(1, min(options.max_clips, 20)),
            min_seconds=max(5, min(options.min_seconds, 180)),
            max_seconds=max(10, min(options.max_seconds, 180)),
            progress_callback=update_progress,
        )
        _write_state(job_id, {"job_id": job_id, "status": "completed", "progress": 100, "stage": "complete", "result": result})
    except Exception as exc:
        _write_state(job_id, {"job_id": job_id, "status": "failed", "progress": 100, "error": str(exc)})


@app.get("/health")
def health():
    ffmpeg = shutil.which("ffmpeg")
    subtitle_filter_available = False
    if ffmpeg:
        try:
            filters = subprocess.run(
                [ffmpeg, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=8,
            )
            subtitle_filter_available = filters.returncode == 0 and " subtitles " in filters.stdout
        except Exception:
            subtitle_filter_available = False
    ffprobe_available = shutil.which("ffprobe") is not None
    whisper_available = importlib.util.find_spec("faster_whisper") is not None
    checks = {
        "ffmpeg": ffmpeg is not None,
        "ffprobe": ffprobe_available,
        "subtitle_filter": subtitle_filter_available,
        "faster_whisper": whisper_available,
    }
    return {
        "status": "ok" if all(checks.values()) else "needs_setup",
        "ready": all(checks.values()),
        "worker": "local",
        "checks": checks,
        "ffmpeg_available": checks["ffmpeg"],
        "ffprobe_available": checks["ffprobe"],
        "subtitle_filter_available": checks["subtitle_filter"],
        "faster_whisper_available": checks["faster_whisper"],
        "whisper_model_size": os.getenv("WHISPER_MODEL_SIZE", "small"),
        "whisper_device": os.getenv("WHISPER_DEVICE", "cpu"),
    }


@app.post("/jobs/from-url")
def create_url_job(payload: UrlJob):
    host = payload.url.host.lower()
    if host not in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}:
        raise HTTPException(status_code=400, detail="Only YouTube URLs are currently supported.")
    raise HTTPException(
        status_code=501,
        detail="URL ingestion is not enabled yet. Upload a video file you own or are authorized to edit.",
    )


@app.post("/jobs/upload")
async def upload_video(file: UploadFile = File(...)):
    allowed = {".mp4", ".mov", ".mkv", ".webm"}
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in allowed:
        raise HTTPException(status_code=400, detail="Upload an MP4, MOV, MKV, or WebM video.")
    job_id = uuid.uuid4().hex
    destination = UPLOADS / f"{job_id}{suffix}"
    size = 0
    max_bytes = int(os.getenv("MAX_UPLOAD_BYTES", str(2 * 1024 * 1024 * 1024)))
    try:
        with destination.open("wb") as out:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > max_bytes:
                    destination.unlink(missing_ok=True)
                    raise HTTPException(status_code=413, detail="Video exceeds the local worker upload limit.")
                out.write(chunk)
    finally:
        await file.close()
    _write_state(job_id, {"job_id": job_id, "status": "uploaded", "progress": 0, "source": destination.name})
    return {"job_id": job_id, "filename": file.filename, "bytes": size, "status": "uploaded"}


@app.post("/jobs/{job_id}/process")
def start_processing(job_id: str, background: BackgroundTasks, options: ProcessOptions = ProcessOptions()):
    _source_for(job_id)
    state = _state_path(job_id)
    if state.exists():
        current = json.loads(state.read_text(encoding="utf-8"))
        if current.get("status") in {"queued", "processing"}:
            raise HTTPException(status_code=409, detail="This job is already processing.")
    _write_state(job_id, {"job_id": job_id, "status": "queued", "progress": 1, "stage": "queued"})
    background.add_task(_run_job, job_id, options)
    return {"job_id": job_id, "status": "queued"}


@app.get("/jobs/{job_id}")
def get_job(job_id: str):
    _source_for(job_id)
    state = _state_path(job_id)
    if not state.exists():
        return {"job_id": job_id, "status": "uploaded", "progress": 0}
    return json.loads(state.read_text(encoding="utf-8"))


@app.get("/jobs/{job_id}/files/{filename}")
def get_output_file(job_id: str, filename: str):
    if not job_id.isalnum() or len(job_id) != 32 or Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Invalid file path.")
    target = OUTPUTS / job_id / filename
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Output file not found.")
    return FileResponse(target, filename=filename)


@app.get("/jobs/{job_id}/result")
def get_result(job_id: str):
    if not job_id.isalnum() or len(job_id) != 32:
        raise HTTPException(status_code=400, detail="Invalid job ID.")
    target = OUTPUTS / job_id / "result.json"
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Result is not ready.")
    return json.loads(target.read_text(encoding="utf-8"))
