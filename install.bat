@echo off
chcp 65001 >nul
echo ========================================================
echo       TalkMate Universal Environment Installer
echo ========================================================
echo.

:: 1. Check for python installation
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH!
    echo Please install Python 3.10+ from https://www.python.org/
    pause
    exit /b 1
)

:: 2. Safety check: ensure TalkMate isn't already running in the background
if exist .venv\Scripts\pythonw.exe (
    ren .venv\Scripts\pythonw.exe pythonw.exe.locked >nul 2>&1
    if %errorlevel% neq 0 (
        echo.
        echo [ERROR] TalkMate Desktop Overlay is currently running!
        echo Please close it before running the installer.
        echo.
        pause
        exit /b 1
    )
    ren .venv\Scripts\pythonw.exe.locked pythonw.exe >nul 2>&1
)

if exist .venv\Scripts\python.exe (
    ren .venv\Scripts\python.exe python.exe.locked >nul 2>&1
    if %errorlevel% neq 0 (
        echo.
        echo [ERROR] TalkMate server is currently running in another window!
        echo Please close the terminal window before running the installer.
        echo.
        pause
        exit /b 1
    )
    ren .venv\Scripts\python.exe.locked python.exe >nul 2>&1
)

:: 3. Create virtual environment if missing
if not exist .venv\Scripts\activate.bat (
    echo Creating virtual environment (.venv)...
    python -m venv .venv
)

:: 4. Activate virtual environment
echo Activating virtual environment...
call .venv\Scripts\activate.bat

:: Upgrade pip
python -m pip install --upgrade pip

:: 5. Detect Hardware (NVIDIA GPU vs CPU)
echo.
echo Probing graphics hardware...
where nvidia-smi >nul 2>&1
if %errorlevel% equ 0 (
    echo [HARDWARE] NVIDIA GPU detected!
    echo Installing PyTorch with CUDA hardware acceleration...
    pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu124
) else (
    echo [HARDWARE] No NVIDIA GPU detected.
    echo Installing CPU-optimized PyTorch build...
    pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
)

:: 6. Install TalkMate dependencies
echo.
echo Installing core TalkMate dependencies...
pip install -r requirements.txt

:: 7. Run Hardware Compatibility & Diagnostics Check
echo.
echo Verifying installation and hardware acceleration...
python setup_check.py

echo ========================================================
echo  SUCCESS! TalkMate is installed and ready.
echo  Double-click 'run.bat' anytime to start the application.
echo ========================================================
pause
