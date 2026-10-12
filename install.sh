#!/usr/bin/env bash
# TalkMate Universal Setup Script for Linux and macOS

set -e

echo "========================================================"
echo "      TalkMate Universal Environment Installer"
echo "========================================================"

# 1. Check for Python
if ! command -v python3 &> /dev/null; then
    echo "[ERROR] Python 3 is not installed or not in PATH!"
    echo "Please install Python 3.10+."
    exit 1
fi

# 2. Create virtual environment
if [ ! -d ".venv" ]; then
    echo "Creating virtual environment (.venv)..."
    python3 -m venv .venv
fi

# 3. Activate virtual environment
echo "Activating virtual environment..."
source .venv/bin/activate

python -m pip install --upgrade pip

# 4. Hardware probe
echo "Probing graphics hardware..."
if command -v nvidia-smi &> /dev/null; then
    echo "[HARDWARE] NVIDIA GPU detected!"
    echo "Installing PyTorch with CUDA acceleration..."
    pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu124
else
    echo "[HARDWARE] No NVIDIA GPU detected. Installing CPU-optimized PyTorch..."
    pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
fi

# 5. Install dependencies
echo "Installing TalkMate dependencies..."
pip install -r requirements.txt

# 6. Run diagnostics
echo "Running hardware verification check..."
python setup_check.py

echo "========================================================"
echo " SUCCESS! TalkMate is installed."
echo " Run './run.sh' to launch TalkMate."
echo "========================================================"
