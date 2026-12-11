@echo off
setlocal
cd /d "%~dp0"

where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo ERROR: FFmpeg was not found. Install FFmpeg and add ffmpeg.exe and ffprobe.exe to PATH.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Creating Python virtual environment...
  py -3.12 -m venv .venv
  if errorlevel 1 (
    echo Could not create the Python 3.12 environment. Install Python 3.12 first.
    pause
    exit /b 1
  )
)

if not exist ".env" copy ".env.example" ".env" >nul
call ".venv\Scripts\activate.bat"
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Dependency installation failed.
  pause
  exit /b 1
)

python -m uvicorn worker.main:app --host 127.0.0.1 --port 8765
pause
