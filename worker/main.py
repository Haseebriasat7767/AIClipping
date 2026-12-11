from __future__ import annotations

import os
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, HttpUrl

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
UPLOADS = DATA / "uploads"
OUTPUTS = ROOT / "outputs"
for folder in (UPLOADS, OUTPUTS):
    folder.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="AIClipping Local Worker", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("AIClIPPING_ALLOWED_ORIGINS", "http://localhost:3000").split(","),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class UrlJob(BaseModel):
    url: HttpUrl


@app.get("/health")
def health():
    return {
        "status": "ok",
        "worker": "local",
        "ffmpeg_available": shutil.which("ffmpeg") is not None,
        "yt_dlp_available": shutil.which("yt-dlp") is not None,
    }


@app.post("/jobs/from-url")
def create_url_job(payload: UrlJob):
    # URL ingestion is intentionally not implemented until rights/access checks
    # and a safe local download workflow are in place.
    host = payload.url.host.lower()
    if host not in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}:
        raise HTTPException(status_code=400, detail="Only YouTube URLs are currently supported.")
    raise HTTPException(
        status_code=501,
        detail="URL ingestion is not enabled yet. Use an authorized local video upload for the current MVP.",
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
    return {"job_id": job_id, "filename": file.filename, "bytes": size, "status": "uploaded"}


@app.get("/jobs/{job_id}")
def get_job(job_id: str):
    # Persistent job state and progress reporting are added with the processing pipeline.
    candidates = list(UPLOADS.glob(f"{job_id}.*"))
    if not candidates:
        raise HTTPException(status_code=404, detail="Job or uploaded source not found.")
    return {"job_id": job_id, "status": "uploaded", "source": candidates[0].name}
