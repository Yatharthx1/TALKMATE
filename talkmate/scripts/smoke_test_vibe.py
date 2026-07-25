"""
Smoke test — End-to-End Vibe Test.

Hooks up:
InputManager -> AudioAnalyzer -> SpeakerEngine -> TranscriptionEngine -> TimelineEngine
AND VibeEngine (Local Semantic Vector Engine).

Usage:
    cd C:\\Users\\YATHARTH\\Desktop\\TALKMATE
    python -m talkmate.scripts.smoke_test_vibe
"""

from __future__ import annotations
import sys
import threading
import time
import pathlib
import os

# Force Windows console to render Unicode Emojis without crashing
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    
# Reroute standard error to a log file so UI redraws don't erase crash logs!
sys.stderr = open("talkmate_error.log", "w", encoding="utf-8")

_repo = str(pathlib.Path(__file__).resolve().parents[2])
if _repo not in sys.path:
    sys.path.insert(0, _repo)

from talkmate.event_bus import EventBus
from talkmate.input_manager.input_manager import InputManager
from talkmate.vibe_engine import VibeEngine

from talkmate.event_bus import EventBus
from talkmate.input_manager.input_manager import InputManager
from talkmate.vibe_engine import VibeEngine
# SpeechBrain imports moved inside main()!

DURATION_S = 60

def main() -> None:
    lock = threading.Lock()
    bus = EventBus()

    print("Initializing pipeline... (Loading AI models)")
    
    # Initialize Transformers (VibeEngine) FIRST to prevent SpeechBrain lazy-load crashes.
    # Because we haven't imported SpeechBrain yet, Transformers can inspect the environment safely.
    vibe_engine = VibeEngine(bus)
    
    # NOW we import the SpeechBrain-dependent modules!
    from talkmate.audio_analyzer import AudioAnalyzer
    from talkmate.speaker_engine import SpeakerEngine
    from talkmate.transcription_engine import TranscriptionEngine
    from talkmate.timeline_engine import TimelineEngine
    
    analyzer = AudioAnalyzer(bus)
    speaker_engine = SpeakerEngine(bus)
    transcription_engine = TranscriptionEngine(bus)
    timeline_engine = TimelineEngine(bus)
    
    import torch
    print("\n" + "="*45)
    print("  HARDWARE ACCELERATION STATUS  ")
    print("="*45)
    print(f"CUDA Available System-wide: {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"GPU Detected: {torch.cuda.get_device_name(0)}")
    print("-" * 45)
    print(f"VAD Engine:         {str(analyzer._vad.device).upper()}")
    print(f"Speaker Engine:     {str(speaker_engine._embedder.device).upper()}")
    print(f"Whisper (Faster):   {str(transcription_engine._transcriber.device).upper()}")
    print(f"Vibe Engine (TLM):  {str(vibe_engine._analyzer.device).upper()}")
    print("="*45 + "\n")

    # We need to globally store the latest timeline to redraw it instantly
    state = {"timeline": []}
    vibe_dict = {}

    def render_ui() -> None:
        os.system('cls' if os.name == 'nt' else 'clear')
        print("--- LIVE CONVERSATION & VIBE TIMELINE ---\n")
        
        for item in state["timeline"]:
            spk_name = item["speaker_name"]
            text = item["text"]
            start_ts = item["start_time"]
            utt_id = item.get("utterance_id")
            
            emoji = vibe_dict.get(utt_id, "⏳(analyzing vibe...)") if item.get("status") == "final" else "🔴(live...)"
            
            mins = int(start_ts // 60)
            secs = int(start_ts % 60)
            
            print(f"[{mins:02d}:{secs:02d}] {spk_name}:")
            print(f"  {text} {emoji}\n")
            
        print("Listening...")

    def on_vibe_detected(payload: dict) -> None:
        with lock:
            vibe_dict[payload["utterance_id"]] = payload["emojis"]
            # The AI finished thinking! Instantly redraw the screen to pop the emoji!
            render_ui()

    def on_conversation_updated(payload: dict) -> None:
        with lock:
            state["timeline"] = payload["timeline"]
            render_ui()

    bus.subscribe("VibeDetected", on_vibe_detected)
    bus.subscribe("ConversationUpdated", on_conversation_updated)

    mgr = InputManager(bus, target_sample_rate=48_000, frame_duration_ms=20)

    print("\n✓ Pipeline initialized.")
    try:
        mgr.start()
    except RuntimeError as exc:
        print(f"\n✗ Failed to start InputManager: {exc}", file=sys.stderr)
        sys.exit(1)
        
    print(f"✓ Locked onto device: {mgr._loopback_device_name}")
    print(f"\nCapturing for {DURATION_S}s — Try being sarcastic or hyping up!\n")
    print("--- LIVE CONVERSATION & VIBE TIMELINE ---\nListening...")

    start = time.monotonic()
    try:
        while time.monotonic() - start < DURATION_S:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n(interrupted)")
    finally:
        mgr.stop()
        print("\n✓ Stopped cleanly.")

if __name__ == "__main__":
    main()
