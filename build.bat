@echo off
if not exist .venv\Scripts\activate.bat (
    echo Please run install.bat first!
    pause
    exit /b
)

call .venv\Scripts\activate.bat
pip install pyinstaller

echo Building TalkMate with PyInstaller (This will take a while)...
:: We use --onedir because bundling PyTorch into a single --onefile .exe 
:: makes it take 5+ minutes to extract itself every time the user launches it!
pyinstaller --noconfirm --onedir --console ^
  --add-data "talkmate/ui/static;talkmate/ui/static" ^
  --hidden-import "uvicorn.logging" ^
  --hidden-import "uvicorn.loops" ^
  --hidden-import "uvicorn.loops.auto" ^
  --hidden-import "uvicorn.protocols" ^
  --hidden-import "uvicorn.protocols.http" ^
  --hidden-import "uvicorn.protocols.http.auto" ^
  --hidden-import "uvicorn.protocols.websockets" ^
  --hidden-import "uvicorn.protocols.websockets.auto" ^
  --hidden-import "uvicorn.lifespan" ^
  --hidden-import "uvicorn.lifespan.on" ^
  --name TalkMate ^
  talkmate/scripts/run_ui.py

echo.
echo ========================================================
echo BUILD COMPLETE! 
echo Your compiled application is inside the "dist\TalkMate" folder.
echo You can zip this folder and send it to your users!
echo ========================================================
pause
