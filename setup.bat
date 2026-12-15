@echo off
setlocal
cd /d "%~dp0"

where ffmpeg >nul 2>&1 || (echo FFmpeg is missing. Install FFmpeg and add it to PATH first. See README.md. & pause & exit /b 1)
where ffprobe >nul 2>&1 || (echo ffprobe is missing from PATH. & pause & exit /b 1)

REM Use Python 3.12: the current ML/audio wheels may not support Python 3.15 yet.
py -3.12 --version >nul 2>&1
if errorlevel 1 (
  echo Python 3.12 (64-bit) was not found.
  echo Please install Python 3.12.10 (64-bit), then run this file again.
  echo Official download page: https://www.python.org/downloads/release/python-31210/
  start "" "https://www.python.org/downloads/release/python-31210/"
  pause
  exit /b 1
)

REM Recreate the virtual environment so it cannot keep an incompatible Python 3.15 interpreter.
if exist ".venv" (
  echo Removing the previous project environment...
  rmdir /s /q ".venv"
  if exist ".venv" (echo Could not remove .venv. Close programs using it and try again. & pause & exit /b 1)
)

echo Creating the Python 3.12 environment...
py -3.12 -m venv .venv
if errorlevel 1 (echo Could not create the Python 3.12 environment. & pause & exit /b 1)

".venv\Scripts\python.exe" --version
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 (echo pip upgrade failed. Check your internet connection and retry. & pause & exit /b 1)

echo Installing video editor dependencies...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (echo Dependency installation failed. Keep this window open and send a screenshot for help. & pause & exit /b 1)

echo.
echo Setup complete. Double-click start.bat.
pause
