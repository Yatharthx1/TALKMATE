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

from talkmate.hardware import setup_cuda_dlls, get_hardware_info, print_hardware_summary

# Register CUDA DLLs before any models or audio libraries load
setup_cuda_dlls()

from talkmate.event_bus import EventBus
from talkmate.config import ConfigManager
from talkmate.input_manager.input_manager import InputManager
from talkmate.audio_analyzer import AudioAnalyzer
from talkmate.speaker_engine import SpeakerEngine
from talkmate.transcription_engine import TranscriptionEngine
from talkmate.timeline_engine import TimelineEngine
from talkmate.vibe_engine import VibeEngine

from talkmate.ui.server import (
    app,
    broadcast_event,
    set_config_manager,
    set_bus,
    set_timeline_engine,
    set_speaker_engine,
)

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

    hw_info = get_hardware_info()
    saved_model = config.get("whisper_model", hw_info.get("recommended_whisper_model", "medium.en"))
    saved_device = config.get("compute_device", "auto")

    # Initialize engines
    print("Loading AI Engines (This might take a second...)")
    _engines['analyzer'] = AudioAnalyzer(bus)
    _engines['speaker'] = SpeakerEngine(bus)
    _engines['transcription'] = TranscriptionEngine(
        bus, initial_model=saved_model, initial_device=saved_device
    )
    _engines['timeline'] = TimelineEngine(bus)
    _engines['vibe'] = VibeEngine(bus)
    _engines['bus'] = bus
    _engines['config'] = config

    set_timeline_engine(_engines['timeline'])
    set_speaker_engine(_engines['speaker'])

    # Forward critical events over the WebSocket bridge
    def on_conversation_updated(payload):
        safe_payload = payload.copy()
        if "timeline" in safe_payload:
            for item in safe_payload["timeline"]:
                item.pop("pcm_bytes", None)
        if "history" in safe_payload:
            for item in safe_payload["history"]:
                item.pop("pcm_bytes", None)
        broadcast_event("ConversationUpdated", safe_payload)

    def on_conversation_cleared(payload):
        broadcast_event("ConversationCleared", payload)

    def on_vibe_detected(payload):
        broadcast_event("VibeDetected", payload)

    def on_engine_status_update(payload):
        broadcast_event("EngineStatusUpdate", payload)

    def on_transcription_completed(payload):
        safe_payload = payload.copy()
        safe_payload.pop("pcm_bytes", None)
        broadcast_event("TranscriptionCompleted", safe_payload)

    def on_speakers_updated(payload):
        broadcast_event("SpeakersUpdated", payload)

    bus.subscribe("ConversationUpdated", on_conversation_updated)
    bus.subscribe("ConversationCleared", on_conversation_cleared)
    bus.subscribe("VibeDetected", on_vibe_detected)
    bus.subscribe("EngineStatusUpdate", on_engine_status_update)
    bus.subscribe("TranscriptionCompleted", on_transcription_completed)
    bus.subscribe("SpeakersUpdated", on_speakers_updated)

    # Push initial settings to all engines so they start with saved config
    initial_settings = config.get_all()
    bus.publish("SettingsChanged", initial_settings)

    mgr = InputManager(bus, target_sample_rate=48_000, frame_duration_ms=20)
    _engines['mgr'] = mgr
    try:
        mgr.start()
        print(f"[OK] Pipeline started securely on {mgr.loopback_device_name}")
    except Exception as e:
        print(f"Failed to start audio pipeline: {e}")


if __name__ == "__main__":
    # Print clean hardware and acceleration diagnostics banner
    print_hardware_summary()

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
    print("  Transcript:   http://localhost:8000/transcript")
    print("=============================================\n")

    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")
