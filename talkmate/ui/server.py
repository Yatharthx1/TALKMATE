import asyncio
import logging
import os
import queue
import subprocess
import sys
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

logger = logging.getLogger("talkmate.server")

app = FastAPI()

# Thread-safe queue to pipe EventBus events to the async UI loop
event_queue = queue.Queue(maxsize=5000)

connected_clients = set()

# Module-level references — injected by run_ui.py
_config_manager = None
_bus = None
_timeline_engine = None
_speaker_engine = None
_overlay_process = None


def set_config_manager(cm):
    """Called by run_ui.py to inject the ConfigManager instance."""
    global _config_manager
    _config_manager = cm


def set_bus(bus):
    """Called by run_ui.py to inject the EventBus instance."""
    global _bus
    _bus = bus


def set_timeline_engine(te):
    """Called by run_ui.py to inject the TimelineEngine instance."""
    global _timeline_engine
    _timeline_engine = te


def set_speaker_engine(se):
    """Called by run_ui.py to inject the SpeakerEngine instance."""
    global _speaker_engine
    _speaker_engine = se


def broadcast_event(event_type: str, payload: dict):
    """
    Called synchronously by the EventBus threads.
    Pushes events into the queue for the FastAPI async loop.
    """
    try:
        event_queue.put_nowait({"type": event_type, "payload": payload})
    except queue.Full:
        try:
            event_queue.get_nowait()
        except queue.Empty:
            pass
        event_queue.put_nowait({"type": event_type, "payload": payload})


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_clients.add(websocket)

    # Stateless UI Reconnect: immediately send current state upon connection (per agents.md)
    try:
        from talkmate.hardware import get_hardware_info
        hw_snapshot = get_hardware_info()
    except Exception:
        hw_snapshot = {}

    try:
        initial_state = {
            "type": "InitialState",
            "payload": {
                "settings": _config_manager.get_all() if _config_manager else {},
                "history": _timeline_engine.get_history() if _timeline_engine else [],
                "timeline": _timeline_engine.get_display_timeline() if _timeline_engine else [],
                "speakers": getattr(_speaker_engine, "get_speakers", lambda: [])() if _speaker_engine else [],
                "hardware": hw_snapshot,
            },
        }
        await websocket.send_json(initial_state)
    except Exception as e:
        logger.warning("Failed to send InitialState to new WebSocket client: %s", e)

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
    Drains the thread-safe queue and broadcasts to all WebSocket clients.
    """
    while True:
        try:
            # Drain up to 20 events per loop tick to maintain responsiveness
            drained = 0
            while not event_queue.empty() and drained < 20:
                event = event_queue.get_nowait()
                drained += 1

                if not connected_clients:
                    continue

                disconnected = set()
                for client in connected_clients:
                    try:
                        await client.send_json(event)
                    except Exception:
                        disconnected.add(client)

                for client in disconnected:
                    if client in connected_clients:
                        connected_clients.remove(client)

            await asyncio.sleep(0.02)  # ~50 FPS refresh rate
        except Exception as e:
            logger.debug("Error in event_broadcaster: %s", e)
            await asyncio.sleep(0.05)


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

@app.get("/api/audio-devices")
def get_audio_devices_api():
    try:
        from talkmate.input_manager.system_audio import get_audio_devices
        return get_audio_devices()
    except Exception as e:
        logger.error("Error fetching audio devices: %s", e)
        return [{"index": -1, "name": "Default System Audio", "is_default": True,
                 "sample_rate": 48000, "channels": 2, "is_loopback": False}]


@app.get("/api/audio-apps")
def get_audio_apps_api():
    try:
        from talkmate.input_manager.system_audio import get_audio_apps
        return get_audio_apps()
    except Exception as e:
        logger.error("Error fetching audio apps: %s", e)
        return []


# ─── Hardware Status API ───────────────────────────────────────

@app.get("/api/hardware-status")
def get_hardware_status_api():
    try:
        from talkmate.hardware import get_hardware_info
        return get_hardware_info()
    except Exception as e:
        logger.error("Error fetching hardware status: %s", e)
        return {
            "has_nvidia_gpu": False,
            "primary_gpu_name": "CPU Only",
            "error": str(e),
        }


# ─── Settings API ──────────────────────────────────────────────

@app.get("/api/settings")
def get_settings():
    if _config_manager is not None:
        return _config_manager.get_all()
    return {}


@app.post("/api/settings")
async def save_settings(request: dict):
    if _config_manager is not None:
        updated = _config_manager.update(request)
        broadcast_event("SettingsUpdated", updated)
        return {"status": "success", "settings": updated}
    return JSONResponse(status_code=500, content={"status": "error", "message": "ConfigManager not initialized"})


# ─── Transcript & Timeline API ─────────────────────────────────

@app.get("/api/transcript")
def get_transcript():
    """Returns the complete, canonical append-only conversation transcript."""
    if _timeline_engine is not None:
        return {"transcript": _timeline_engine.get_history()}
    return {"transcript": []}


@app.post("/api/transcript/clear")
def clear_transcript():
    """Clears the live conversation transcript."""
    if _timeline_engine is not None:
        _timeline_engine.clear()
        broadcast_event("ConversationCleared", {})
        return {"status": "success"}
    return JSONResponse(status_code=500, content={"status": "error", "message": "TimelineEngine not initialized"})


# ─── Speaker Management API ────────────────────────────────────

@app.get("/api/speakers")
def get_speakers():
    """Returns all recognized speakers and their display names."""
    if _speaker_engine is not None and hasattr(_speaker_engine, "get_speakers"):
        return {"speakers": _speaker_engine.get_speakers()}
    return {"speakers": []}


@app.post("/api/speaker/rename")
async def rename_speaker(request: dict):
    """Allows renaming a speaker identity (e.g. Unknown 1 -> Aryan)."""
    sid = request.get("speaker_id")
    new_name = request.get("new_name")
    if not sid or not new_name:
        return JSONResponse(status_code=400, content={"status": "error", "message": "speaker_id and new_name required"})

    if _bus is not None:
        _bus.publish("RenameSpeaker", {"speaker_id": sid, "new_name": new_name})
        speakers = getattr(_speaker_engine, "get_speakers", lambda: [])() if _speaker_engine else []
        broadcast_event("SpeakersUpdated", {"speakers": speakers})
        return {"status": "success", "speaker_id": sid, "new_name": new_name}

    return JSONResponse(status_code=500, content={"status": "error", "message": "EventBus not initialized"})


# ─── Overlay Launcher API ──────────────────────────────────────

@app.post("/api/launch-overlay")
def launch_overlay():
    global _overlay_process
    try:
        if _overlay_process is not None and _overlay_process.poll() is None:
            return {"status": "error", "message": "Overlay is already running"}

        repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        python_exec = sys.executable
        creation_flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW

        env = os.environ.copy()
        env["PYTHONPATH"] = repo_root + os.pathsep + env.get("PYTHONPATH", "")

        _overlay_process = subprocess.Popen(
            [python_exec, "-m", "talkmate.scripts.overlay_qt"],
            cwd=repo_root,
            env=env,
            creationflags=creation_flags,
        )
        return {"status": "success"}
    except Exception as e:
        logger.error("Error launching overlay: %s", e, exc_info=True)
        return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})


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
        return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})
