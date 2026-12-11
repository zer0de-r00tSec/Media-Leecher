@echo off
rem Startet Media-Leecher. QR-Code und Adressen erscheinen in diesem Fenster.
chcp 65001 >nul
title Media-Leecher
cd /d "%~dp0"
set "PATH=%~dp0ffmpeg;%PATH%"
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set MEDIA_LEECHER_DIST=windows
"%~dp0python\python.exe" -m app.server
echo.
pause
