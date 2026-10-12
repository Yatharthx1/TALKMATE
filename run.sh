#!/usr/bin/env bash
# TalkMate Launcher Script for Linux and macOS

set -e

if [ ! -f ".venv/bin/activate" ]; then
    echo "[ERROR] Virtual environment not found! Please run ./install.sh first."
    exit 1
fi

source .venv/bin/activate
echo "Starting TalkMate Server & Dashboard..."

# Open browser if command is available
if command -v xdg-open &> /dev/null; then
    (sleep 1.5 && xdg-open "http://localhost:8000/dashboard") &
elif command -v open &> /dev/null; then
    (sleep 1.5 && open "http://localhost:8000/dashboard") &
fi

python -m talkmate.scripts.run_ui
