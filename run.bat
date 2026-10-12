@echo off
chcp 65001 >nul
title TalkMate Live Subtitles & Vibe Engine

if not exist .venv\Scripts\activate.bat (
    echo [ERROR] Virtual environment not found! Please run install.bat first.
    pause
    exit /b
)

call .venv\Scripts\activate.bat
echo Starting TalkMate Server & Dashboard...
start "" "http://localhost:8000/dashboard"
python -m talkmate.scripts.run_ui
pause
