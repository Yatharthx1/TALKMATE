import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os
import queue

app = FastAPI()

# Thread-safe queue to pipe EventBus events to the async UI loop
event_queue = queue.Queue()

connected_clients = set()

# Module-level references — set by run_ui.py before the server starts
_config_manager = None
_bus = None


def set_config_manager(cm):
    """Called by run_ui.py to inject the ConfigManager instance."""
    global _config_manager
    _config_manager = cm


def set_bus(bus):
    """Called by run_ui.py to inject the EventBus instance."""
    global _bus
    _bus = bus


def broadcast_event(event_type: str, payload: dict):
    """
    Called synchronously by the EventBus threads.
    Pushes events into the queue for the FastAPI async loop.
    """
    event_queue.put({"type": event_type, "payload": payload})

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_clients.add(websocket)
    try:
        while True:
            # Keep the connection alive
            await websocket.receive_text()
    except WebSocketDisconnect:
        if websocket in connected_clients:
            connected_clients.remove(websocket)

async def event_broadcaster():
    """
    Runs in the FastAPI background loop.
    Constantly drains the thread-safe queue and broadcasts to all WebSocket clients.
    """
    while True:
        try:
            if not event_queue.empty():
                event = event_queue.get_nowait()
                disconnected = set()
                print(f"[WS SERVER] Broadcasting {event['type']} to {len(connected_clients)} clients!", flush=True)
                for client in connected_clients:
                    try:
                        await client.send_json(event)
                    except Exception:
                        disconnected.add(client)
                
                # Cleanup dead clients safely
                for client in disconnected:
                    if client in connected_clients:
                        connected_clients.remove(client)
            else:
                await asyncio.sleep(0.02) # 50 FPS refresh rate
        except Exception:
            await asyncio.sleep(0.1)

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(event_broadcaster())

# Serve OBS frontend assets
static_dir = os.path.join(os.path.dirname(__file__), "static")
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/")
def read_root():
    return FileResponse(os.path.join(static_dir, "index.html"))

@app.get("/dashboard")
def read_dashboard():
    return FileResponse(os.path.join(static_dir, "dashboard.html"))

@app.get("/transcript")
def read_transcript():
    return FileResponse(os.path.join(static_dir, "transcript.html"))

# ─── System Audio API ──────────────────────────────────────────
# Lazy-imported so the server doesn't crash if pyaudio isn't available

@app.get("/api/audio-devices")
def get_audio_devices_api():
    try:
        from talkmate.input_manager.system_audio import get_audio_devices
        return get_audio_devices()
    except Exception as e:
        return [{"index": -1, "name": "Default System Audio", "is_default": True,
                 "sample_rate": 48000, "channels": 2, "is_loopback": False}]

@app.get("/api/audio-apps")
def get_audio_apps_api():
    try:
        from talkmate.input_manager.system_audio import get_audio_apps
        return get_audio_apps()
    except Exception as e:
        return []


# ─── Settings API ──────────────────────────────────────────────
# Backed by ConfigManager (JSON file on disk + EventBus hot-reload)

@app.get("/api/settings")
def get_settings():
    if _config_manager is not None:
        return _config_manager.get_all()
    # Fallback if ConfigManager hasn't been injected yet
    return {}

@app.post("/api/settings")
async def save_settings(request: dict):
    if _config_manager is not None:
        updated = _config_manager.update(request)
        # Broadcast to frontend so the OBS overlay updates its look immediately
        broadcast_event("SettingsUpdated", updated)
        return {"status": "success"}
    return {"status": "error", "message": "ConfigManager not initialized"}

_overlay_process = None

@app.post("/api/launch-overlay")
def launch_overlay():
    global _overlay_process
    import subprocess
    import sys
    try:
        if _overlay_process is not None and _overlay_process.poll() is None:
            return {"status": "error", "message": "Overlay is already running"}
            
        script_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "overlay_qt.py")
        
        python_exec = sys.executable.replace("python.exe", "pythonw.exe")
        if not os.path.exists(python_exec):
            python_exec = sys.executable
            
        _overlay_process = subprocess.Popen([python_exec, script_path], creationflags=0x00000008)
        return {"status": "success"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/stop-overlay")
def stop_overlay():
    global _overlay_process
    try:
        if _overlay_process is not None:
            _overlay_process.terminate()
            _overlay_process = None
            return {"status": "success"}
        return {"status": "error", "message": "Overlay is not running"}
    except Exception as e:
        return {"status": "error", "message": str(e)}
