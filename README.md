# AIClipping

Automatic drama/video clipping with locally-run Python processing.

## Product direction
- Paste a YouTube URL only for content the user owns or is authorized to download, or upload an authorized local video.
- Analyze scenes locally with Python/OpenCV/PySceneDetect and audio features.
- Generate candidate highlights automatically; preserve complete dialogue where possible.
- Transcribe speech locally with Faster-Whisper and render Urdu subtitles (RTL).
- Export vertical 9:16 MP4 clips with source branding/logo where present and legally permitted.
- No Gemini, OpenAI, Claude, or paid AI inference APIs.

## Important deployment architecture
Vercel will host the web interface and lightweight API/control plane. It is not the long-running local AI worker. Full-episode video analysis, model inference, and FFmpeg rendering should run in the user's own computer using the Python worker in worker/. The web app will communicate with that worker only when the user explicitly connects it. This avoids pretending that a serverless Vercel Function is a persistent GPU/CPU workstation.

Vercel Functions have request-duration, memory, bundle, and request-body limits. Large video uploads and long processing jobs should not be sent through a normal function request. See:
- https://vercel.com/docs/functions/limitations
- https://vercel.com/docs/functions/runtimes/python

## Current status
Repository initialized. Implementation will be added in staged, testable commits. No deployment has been performed.

## Rights and platform access
The app must not bypass DRM, private video restrictions, or platform access controls. YouTube URL ingestion must be used only where downloading/processing is authorized and technically permitted. A local file upload is the fallback.

## Planned components
- web/: Next.js dashboard, project form, job status, clip preview.
- worker/: local FastAPI service, video analysis, transcription, subtitle rendering, FFmpeg export.
- docs/: setup, architecture, testing, deployment notes.
