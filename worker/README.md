# Local Python Worker

The heavy video pipeline runs on the user's computer. Vercel is intended for the dashboard only; video files, transcription and rendering stay local.

## Requirements
- Python 3.12
- FFmpeg (including ffprobe) installed and available on PATH
- 8 GB RAM recommended; more memory/GPU improves transcription speed
- Optional NVIDIA GPU; CPU mode is supported but slower. Set `WHISPER_DEVICE=cuda` to request CUDA and `WHISPER_MODEL_SIZE=medium` (or another Faster-Whisper model size) to change the local model.

## Setup
From the repository root:

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# Optional: copy .env.example to .env and adjust local settings.
uvicorn worker.main:app --host 127.0.0.1 --port 8765
```

Health/readiness check: http://127.0.0.1:8765/health. It reports whether FFmpeg, FFprobe, the FFmpeg subtitles/libass filter, and Faster-Whisper are available, plus the configured local model size and device. A `ready: true` response means the required components were detected; it does not download or load the speech model.

## Pipeline
1. Upload an authorized MP4, MOV, MKV or WebM file to `POST /jobs/upload`.
2. Start local processing with `POST /jobs/{job_id}/process`.
3. Poll `GET /jobs/{job_id}` until completed or failed.
4. Fetch JSON results from `GET /jobs/{job_id}/result`.
5. Download clips and thumbnails from `GET /jobs/{job_id}/files/{filename}`.

The worker uses PySceneDetect for scene boundaries, Faster-Whisper for local Urdu transcription, a streaming FFmpeg audio-energy pass, a transparent heuristic to rank candidate scenes, and FFmpeg for vertical MP4 rendering and subtitle burn-in. The first transcription run downloads the selected open-source model; subsequent runs use the local cache. No external AI inference API is called.

## Dashboard
The Next.js dashboard is in `web/`. Run it locally with `cd web && npm install && npm run dev`. It connects to the local worker at `http://127.0.0.1:8765`.

For a dashboard hosted on Vercel, configure `AICLIPPING_ALLOWED_ORIGINS` on the local worker to the exact dashboard origin. Browser local-network permissions and CORS may require user approval. Never expose the worker port directly to the public internet.

## Current limitations
- YouTube URL ingestion is intentionally disabled. Use a local file you own or are authorized to edit.
- Highlight selection is a first-pass heuristic (scene boundaries, speech density and a small Urdu hook-word list), not a trained semantic highlight model.
- 9:16 rendering uses a blurred background with the complete original frame centered in front to help retain source banners/logos. Review outputs before publishing.
- Subtitle shaping depends on FFmpeg's libass/FriBidi support and installed Urdu fonts. The worker health check reports whether the FFmpeg subtitles filter is present. If glyphs are disconnected or missing, install a suitable Urdu font and verify the local FFmpeg build.
- The API currently runs one processing task per worker process; do not use it as a multi-user public service.
