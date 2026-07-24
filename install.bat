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

:: Safety check to ensure TalkMate isn't already running in the background
if exist .venv\Scripts\pythonw.exe (
    ren .venv\Scripts\pythonw.exe pythonw.exe.locked >nul 2>&1
    if %errorlevel% neq 0 (
        echo.
        echo [ERROR] TalkMate is currently running in the background!
        echo Please close the TalkMate Desktop Overlay before running the installer.
        echo ^(You can also use Task Manager to end 'pythonw.exe'^)
        echo.
        pause
        exit /b
    )
    ren .venv\Scripts\pythonw.exe.locked pythonw.exe >nul 2>&1
)

if exist .venv\Scripts\python.exe (
    ren .venv\Scripts\python.exe python.exe.locked >nul 2>&1
    if %errorlevel% neq 0 (
        echo.
        echo [ERROR] TalkMate server is currently running!
        echo Please close the TalkMate terminal window before running the installer.
        echo.
        pause
        exit /b
    )
    ren .venv\Scripts\python.exe.locked python.exe >nul 2>&1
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
