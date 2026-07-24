"""
Smoke test — End-to-End Transcription Test.

Hooks up:
InputManager -> AudioAnalyzer -> SpeakerEngine -> TranscriptionEngine

Captures live system audio, diarizes it, and transcribes the 
words spoken into the terminal.

Usage:
    cd C:\\Users\\YATHARTH\\Desktop\\TALKMATE
    python -m talkmate.scripts.smoke_test_transcription
"""

from __future__ import annotations

import sys
import threading
import time
import pathlib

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

DURATION_S = 45

def main() -> None:
    lock = threading.Lock()
    state = {"transcripts": 0}

    bus = EventBus()

    # 1. Initialize the entire pipeline
    print("Initializing pipeline... (This may take a moment to load the Whisper model into RAM)")
    analyzer = AudioAnalyzer(bus)
    speaker_engine = SpeakerEngine(bus)
    transcription_engine = TranscriptionEngine(bus)
    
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

    # 2. Callback to listen for the final transcript
    def on_transcription(payload: dict) -> None:
        with lock:
            state["transcripts"] += 1
            
        spk_name = payload["speaker_name"]
        text = payload["text"]
        start_ts = payload["start_time"]
        end_ts = payload["end_time"]
        
        # Display it like a chat app!
        print(f"\n[{start_ts:>05.1f}s - {end_ts:>05.1f}s] {spk_name}:")
        print(f"  \"{text}\"")

    bus.subscribe("TranscriptionCompleted", on_transcription)

    # 3. Initialize Input Manager
    mgr = InputManager(bus, target_sample_rate=48_000, frame_duration_ms=20)

    print("\n[OK] Pipeline initialized.")
    try:
        mgr.start()
    except RuntimeError as exc:
        print(f"\n[ERROR] Failed to start InputManager: {exc}", file=sys.stderr)
        sys.exit(1)
        
    print(f"[OK] Locked onto device: {mgr._loopback_device_name}")
    print(f"\nCapturing for {DURATION_S}s — Speak into a mic or play a YouTube video!\n")
    print("--- LIVE TRANSCRIPTION ---")

    start = time.monotonic()
    try:
        while time.monotonic() - start < DURATION_S:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n(interrupted)")
    finally:
        mgr.stop()
        with lock:
            total = state["transcripts"]
        print(f"\n[OK] Stopped cleanly. Generated {total} text transcripts.")

if __name__ == "__main__":
    main()
