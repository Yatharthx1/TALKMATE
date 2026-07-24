"""
Smoke test — End-to-End Timeline Test.

Hooks up:
InputManager -> AudioAnalyzer -> SpeakerEngine -> TranscriptionEngine -> TimelineEngine

Captures live system audio, diarizes it, transcribes it, and sews it together
into beautiful, merged paragraphs.

Usage:
    cd C:\\Users\\YATHARTH\\Desktop\\TALKMATE
    python -m talkmate.scripts.smoke_test_timeline
"""

from __future__ import annotations

import sys
import threading
import time
import pathlib
import os

# ── bootstrap ──────────────────────────────────────────────────────────
_repo = str(pathlib.Path(__file__).resolve().parents[2])
if _repo not in sys.path:
    sys.path.insert(0, _repo)
# ───────────────────────────────────────────────────────────────────────

from talkmate.event_bus import EventBus
from talkmate.input_manager.input_manager import InputManager
from talkmate.audio_analyzer import AudioAnalyzer
from talkmate.speaker_engine import SpeakerEngine
from talkmate.transcription_engine import TranscriptionEngine
from talkmate.timeline_engine import TimelineEngine
from talkmate.output_manager import OutputManager, JsonAdapter, TxtAdapter

DURATION_S = 60

def main() -> None:
    lock = threading.Lock()
    state = {"updates": 0}

    bus = EventBus()

    print("Initializing pipeline... (Loading AI models)")
    analyzer = AudioAnalyzer(bus)
    speaker_engine = SpeakerEngine(bus)
    transcription_engine = TranscriptionEngine(bus)
    timeline_engine = TimelineEngine(bus)
    
    # Add Output Manager with disk exporters
    output_mgr = OutputManager(bus)
    output_dir = os.path.join(os.getcwd(), "talkmate_exports")
    output_mgr.add_adapter(JsonAdapter(output_dir))
    output_mgr.add_adapter(TxtAdapter(output_dir))
    
    import torch
    print("\n" + "="*45)
    print("  HARDWARE ACCELERATION STATUS  ")
    print("="*45)
    print(f"CUDA Available System-wide: {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"GPU Detected: {torch.cuda.get_device_name(0)}")
    print("-" * 45)
    print(f"VAD Engine (Silero):          {str(analyzer._vad.device).upper()}")
    print(f"Speaker Engine (ECAPA-TDNN):  {str(speaker_engine._embedder.device).upper()}")
    print(f"Transcription (Whisper):      {str(transcription_engine._transcriber.device).upper()}")
    print("="*45 + "\n")

    # 2. Callback to listen for the ConversationUpdated event!
    def on_conversation_updated(payload: dict) -> None:
        with lock:
            state["updates"] += 1
            
        timeline = payload["timeline"]
        
        # Clear the terminal so it looks like a live-updating app
        os.system('cls' if os.name == 'nt' else 'clear')
        print("--- LIVE CONVERSATION TIMELINE ---\n")
        
        for item in timeline:
            spk_name = item["speaker_name"]
            text = item["text"]
            start_ts = item["start_time"]
            
            # Convert seconds to MM:SS format
            mins = int(start_ts // 60)
            secs = int(start_ts % 60)
            
            print(f"[{mins:02d}:{secs:02d}] {spk_name}:")
            print(f"  {text}\n")
            
        print("Listening...")

    bus.subscribe("ConversationUpdated", on_conversation_updated)

    # 3. Initialize Input Manager
    mgr = InputManager(bus, target_sample_rate=48_000, frame_duration_ms=20)

    print("\n✓ Pipeline initialized.")
    try:
        mgr.start()
    except RuntimeError as exc:
        print(f"\n✗ Failed to start InputManager: {exc}", file=sys.stderr)
        sys.exit(1)
        
    print(f"✓ Locked onto device: {mgr._loopback_device_name}")
    print(f"\nCapturing for {DURATION_S}s — Speak into a mic or play a YouTube video!\n")
    print("--- LIVE CONVERSATION TIMELINE ---\nListening...")

    start = time.monotonic()
    try:
        while time.monotonic() - start < DURATION_S:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n(interrupted)")
    finally:
        mgr.stop()
        with lock:
            total = state["updates"]
        print(f"\n✓ Stopped cleanly. Rendered {total} timeline updates.")

if __name__ == "__main__":
    main()
