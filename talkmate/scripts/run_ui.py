import sys
import os

# Limit CPU thread thrashing for PyTorch models running in parallel
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

import threading
import uvicorn
import pathlib

try:
    import torch
    torch.set_num_threads(1)
except ImportError:
    pass


_repo = str(pathlib.Path(__file__).resolve().parents[2])
if _repo not in sys.path:
    sys.path.insert(0, _repo)

from talkmate.event_bus import EventBus
from talkmate.config import ConfigManager
from talkmate.input_manager.input_manager import InputManager
from talkmate.audio_analyzer import AudioAnalyzer
from talkmate.speaker_engine import SpeakerEngine
from talkmate.transcription_engine import TranscriptionEngine
from talkmate.timeline_engine import TimelineEngine
from talkmate.vibe_engine import VibeEngine

from talkmate.ui.server import app, broadcast_event, set_config_manager, set_bus

# Keep strong references to the engines so Python doesn't garbage collect them!
_engines = {}

def start_pipeline():
    """Starts the entire AI engine stack in a background thread."""
    global _engines
    bus = EventBus()
    
    # Initialize the persistent config manager and wire it to the EventBus
    config = ConfigManager(bus=bus)
    set_config_manager(config)
    set_bus(bus)
    
    # Initialize engines
    print("Loading AI Engines (This might take a second...)")
    _engines['analyzer'] = AudioAnalyzer(bus)
    _engines['speaker'] = SpeakerEngine(bus)
    _engines['transcription'] = TranscriptionEngine(bus)
    _engines['timeline'] = TimelineEngine(bus)
    _engines['vibe'] = VibeEngine(bus)
    _engines['bus'] = bus
    _engines['config'] = config
    
    # Forward critical events over the WebSocket bridge
    def on_conversation_updated(payload):
        # We must strip raw audio bytes before sending to the browser, otherwise JSON serialization crashes!
        safe_payload = payload.copy()
        if "timeline" in safe_payload:
            for item in safe_payload["timeline"]:
                item.pop("pcm_bytes", None)
        broadcast_event("ConversationUpdated", safe_payload)

    def on_vibe_detected(payload):
        broadcast_event("VibeDetected", payload)
        
    def on_engine_status_update(payload):
        broadcast_event("EngineStatusUpdate", payload)
        
    def on_transcription_completed(payload):
        safe_payload = payload.copy()
        safe_payload.pop("pcm_bytes", None)
        broadcast_event("TranscriptionCompleted", safe_payload)
        
    bus.subscribe("ConversationUpdated", on_conversation_updated)
    bus.subscribe("VibeDetected", on_vibe_detected)
    bus.subscribe("EngineStatusUpdate", on_engine_status_update)
    bus.subscribe("TranscriptionCompleted", on_transcription_completed)
    
    # Push initial settings to all engines so they start with saved config
    initial_settings = config.get_all()
    bus.publish("SettingsChanged", initial_settings)
    
    mgr = InputManager(bus, target_sample_rate=48_000, frame_duration_ms=20)
    _engines['mgr'] = mgr
    try:
        mgr.start()
        print(f"✓ Pipeline started securely on {mgr._loopback_device_name}")
    except Exception as e:
        print(f"Failed to start audio pipeline: {e}")

if __name__ == "__main__":
    # 1. Boot up the Heavy AI Pipeline on a daemon thread
    pipeline_thread = threading.Thread(target=start_pipeline, daemon=True)
    pipeline_thread.start()
    
    # 2. Automatically launch Dashboard in Browser
    import webbrowser
    threading.Timer(1.5, lambda: webbrowser.open("http://localhost:8000/dashboard")).start()

    # 3. Boot up the Lightning-Fast ASGI Server on the main thread
    print("\n=============================================")
    print("  TALKMATE UI SERVER IS LIVE! (Ready)")
    print("  OBS Overlay:  http://localhost:8000")
    print("  Dashboard:    http://localhost:8000/dashboard")
    print("=============================================\n")
    
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="error")
