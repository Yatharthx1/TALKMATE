"""
Smoke test — Real-world test for the Speaker Engine.

Hooks up the InputManager, AudioAnalyzer, and SpeakerEngine.
Captures system audio, detects speech, extracts voice embeddings, 
clusters them, and prints out the identified speaker chunks.

Usage:
    cd C:\\Users\\YATHARTH\\Desktop\\TALKMATE
    python -m talkmate.scripts.smoke_test_speaker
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

DURATION_S = 30

def main() -> None:
    lock = threading.Lock()
    state = {"chunks": 0}

    bus = EventBus()

    # 1. Initialize the pipeline
    analyzer = AudioAnalyzer(bus)
    speaker_engine = SpeakerEngine(bus)

    # 2. Callback to listen for Speaker Engine's output
    def on_speaker(payload: dict) -> None:
        with lock:
            state["chunks"] += 1
            
        spk_id = payload["speaker_id"]
        spk_name = payload["speaker_name"]
        ts = payload["start_time"]
        
        # Calculate duration of this chunk
        bytes_len = len(payload["pcm_bytes"])
        # 16-bit mono = 2 bytes per sample
        samples = bytes_len / 2
        duration = samples / payload["sample_rate"]
        
        print(f"[{ts:>6.2f}s] 🗣️ {spk_name} ({spk_id}) spoke for {duration:.2f}s")

    bus.subscribe("SpeakerDetected", on_speaker)

    # 3. Initialize Input Manager
    mgr = InputManager(bus, target_sample_rate=48_000, frame_duration_ms=20)

    print("Starting real-world Speaker Engine test...")
    print("WARNING: First run will download the SpeechBrain ECAPA-TDNN model (~80MB).\n")
    try:
        mgr.start()
    except RuntimeError as exc:
        print(f"\n✗ Failed to start InputManager: {exc}", file=sys.stderr)
        sys.exit(1)
        
    print(f"✓ Locked onto device: {mgr._loopback_device_name}")
    print(f"\nCapturing for {DURATION_S}s — Try having 2 different people speak!\n")
    print("--- LIVE SPEAKER DETECTION ---")

    start = time.monotonic()
    try:
        while time.monotonic() - start < DURATION_S:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n(interrupted)")
    finally:
        mgr.stop()
        with lock:
            total = state["chunks"]
        print(f"\n✓ Stopped cleanly. Emitted {total} distinct speaker chunks.")

if __name__ == "__main__":
    main()
