# AIClipping

A local-first video clipping studio: identify promising moments in authorized long-form videos, transcribe Urdu speech locally, and render vertical clips with Urdu subtitles.

## Architecture
- `web/`: Next.js dashboard (can later be hosted on Vercel).
- `worker/`: Python FastAPI worker running on the user's own computer.
- FFmpeg + PySceneDetect: local media inspection, scene detection and rendering.
- Faster-Whisper: local Urdu transcription; no hosted AI inference API.
- Local filesystem: source videos, job state, subtitles, clips and thumbnails.

**Important:** Vercel is not the video-processing engine. Standard serverless functions are not appropriate for long video uploads, local model inference or multi-minute rendering. The dashboard can be deployed separately after the repository is completed and tested, while processing remains on the user's computer.

## Quick start
1. Install Python 3.12 and FFmpeg/ffprobe.
2. From the repository root, create a virtual environment and run `pip install -r requirements.txt`.
3. Start the worker: `uvicorn worker.main:app --host 127.0.0.1 --port 8765`.
4. In another terminal: `cd web && npm install && npm run dev`.
5. Open the dashboard shown by Next.js and upload a video you own or are authorized to edit.

See [worker setup and API details](worker/README.md).

## Current implementation status
- Local upload API, job status, FFmpeg capability checks and stage-level processing progress: implemented.
- Local scene detection, streamed audio-energy analysis, source validation and silent-video handling: implemented.
- Local Urdu transcription and clip-synced SRT generation: implemented.
- Heuristic highlight ranking combines scene boundaries, Urdu speech density, hook words and audio energy; it is an initial baseline, not a trained semantic model.
- Vertical MP4 rendering, subtitle burn-in and source-frame thumbnails: implemented.
- Next.js dashboard: initial functional UI implemented.
- Automated CI: Python tests and Next.js production build have passed in GitHub Actions.
- YouTube URL ingestion: disabled pending a rights-compliant workflow.
- Vercel deployment: intentionally deferred until the repository is tested and the local processing workflow is validated.

## Content rights
Only process videos you own or have explicit permission to download, edit and publish. This project does not bypass DRM, private-video restrictions or access controls.
