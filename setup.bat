@echo off
setlocal
cd /d "%~dp0"
title FFmpeg Video Editor - Setup

echo ==========================================
echo   FFmpeg Video Editor - First-time setup
echo ==========================================
echo.

REM Python 3.14 is used for the speech recognition dependencies.
py -3.14 --version >nul 2>&1
if errorlevel 1 goto no_python

if exist ".venv" (
  echo Removing the previous virtual environment...
  rmdir /s /q ".venv"
)

echo Creating the Python 3.14 environment...
py -3.14 -m venv .venv
if errorlevel 1 goto setup_failed

echo.
echo Updating pip...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto setup_failed

echo.
echo Installing speech and voice dependencies. This may take several minutes...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto setup_failed

echo.
echo ==========================================
echo   Setup complete!
echo   Next: install FFmpeg if it is not installed,
echo   then double-click start.bat.
echo ==========================================
pause
exit /b 0

:no_python
echo Python 3.14 was not found by the Windows Python Launcher.
echo Install Python 3.14.11 (64-bit) and make sure Python Launcher is selected:
echo https://www.python.org/downloads/release/python-31411/
echo.
pause
exit /b 1

:setup_failed
echo.
echo Setup failed. Please take a screenshot of this window and send it here.
echo.
pause
exit /b 1
