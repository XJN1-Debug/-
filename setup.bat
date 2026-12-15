@echo off
cd /d "%~dp0"
where ffmpeg >nul 2>&1 || (echo Install FFmpeg and add it to PATH first. See README.md. & pause & exit /b 1)
where ffprobe >nul 2>&1 || (echo ffprobe is missing from PATH. & pause & exit /b 1)
py -3 -m venv .venv || (pause & exit /b 1)
".venv\Scripts\python.exe" -m pip install --upgrade pip || (pause & exit /b 1)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || (pause & exit /b 1)
echo Setup complete. Double-click start.bat.
pause
