@echo off
echo ========================================================
echo TalkMate Environment Setup
echo ========================================================
echo.

:: Check for python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo Python is not installed or not in PATH! Please install Python 3.10+ first.
    pause
    exit /b
)

echo Creating virtual environment...
python -m venv .venv

echo Activating environment...
call .venv\Scripts\activate.bat

echo Installing PyTorch with CUDA support (This may take a while)...
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121

echo Installing other dependencies...
pip install -r requirements.txt

echo.
echo ========================================================
echo SUCCESS! TalkMate is installed.
echo Double-click 'run.bat' to start the application.
echo ========================================================
pause
