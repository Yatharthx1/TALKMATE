@echo off
if not exist .venv\Scripts\activate.bat (
    echo Virtual environment not found! Please run install.bat first.
    pause
    exit /b
)

call .venv\Scripts\activate.bat
echo Starting TalkMate Server & Dashboard...
start "" "http://localhost:8000/dashboard"
python talkmate\scripts\run_ui.py
pause
