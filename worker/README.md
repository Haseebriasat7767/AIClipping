# Local Python Worker

This worker runs on the user's computer, not inside a Vercel Function.

## Requirements
- Python 3.12
- FFmpeg installed and available on PATH
- Optional NVIDIA GPU for faster local transcription; CPU mode is supported but slower

## Setup
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn worker.main:app --host 127.0.0.1 --port 8765 --reload
```

From the repository root, run the command above. Health check: http://127.0.0.1:8765/health

Only process videos you own or are authorized to download and edit. URL ingestion is not enabled in this first scaffold; authorized local uploads are accepted.
