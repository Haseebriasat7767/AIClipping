@echo off
setlocal
cd /d "%~dp0web"

where node >nul 2>nul
if errorlevel 1 (
  echo ERROR: Node.js was not found. Install Node.js 20 or newer first.
  pause
  exit /b 1
)

if not exist "node_modules" (
  echo Installing dashboard dependencies...
  npm install
  if errorlevel 1 (
    echo Dependency installation failed.
    pause
    exit /b 1
  )
)

npm run dev
pause
