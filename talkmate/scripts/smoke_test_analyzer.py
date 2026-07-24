"""
Smoke test — Real-world test for Audio Analyzer.

Hooks up the InputManager to the AudioAnalyzer via the EventBus, 
captures system audio for 15 seconds, and prints a live stream of 
the audio analysis metadata.

Usage:
    cd C:\\Users\\YATHARTH\\Desktop\\TALKMATE
    python -m talkmate.scripts.smoke_test_analyzer
"""

from __future__ import annotations

import sys
import threading
import time

# ── bootstrap ──────────────────────────────────────────────────────────
# Ensure the repo root is on sys.path so `talkmate` is importable
import pathlib
_repo = str(pathlib.Path(__file__).resolve().parents[2])
if _repo not in sys.path:
    sys.path.insert(0, _repo)
# ───────────────────────────────────────────────────────────────────────

from talkmate.event_bus import EventBus
from talkmate.input_manager.input_manager import InputManager
from talkmate.audio_analyzer import AudioAnalyzer

DURATION_S = 15

def main() -> None:
    # We will print out every 10th analysis event to avoid flooding the console
    lock = threading.Lock()
    state = {"event_count": 0}

    bus = EventBus()

    # 1. Initialize the Analyzer (it subscribes to AudioFrameReceived)
    analyzer = AudioAnalyzer(bus)

    # 2. Callback to listen for the Analyzer's output
    def on_analysis(metadata: dict) -> None:
        with lock:
            state["event_count"] += 1
            count = state["event_count"]
            
        # Print ~5 times a second (assuming 20ms frames = 50 frames/sec)
        if count % 10 == 0:
            speech_str = "🟢 SPEECH " if metadata["speech"] else "⚪ silence"
            noise = metadata["noise_level"]
            clip_str = "⚠️ CLIP" if metadata["clipping"] else "      "
            
            # Format a nice output bar for noise level
            bar_len = int(noise * 100)
            bar = "█" * min(bar_len, 20)
            
            print(f"[{metadata['timestamp']:>6.2f}s] {speech_str} | Noise: {noise:>.4f} {bar:<20} | {clip_str}")

    bus.subscribe("AudioAnalysisCompleted", on_analysis)

    # 3. Initialize Input Manager
    mgr = InputManager(bus, target_sample_rate=48_000, frame_duration_ms=20)

    print("Starting real-world Audio Analyzer test...")
    print("WARNING: First run may take a moment to download the Silero VAD model (20-40MB).\n")
    try:
        mgr.start()
    except RuntimeError as exc:
        print(f"\n✗ Failed to start InputManager: {exc}", file=sys.stderr)
        sys.exit(1)
        
    print(f"✓ Locked onto device: {mgr._loopback_device_name}")
    print(f"\nCapturing for {DURATION_S}s — Try talking, playing music, or staying silent!\n")
    print("--- LIVE ANALYSIS ---")

    start = time.monotonic()
    try:
        while time.monotonic() - start < DURATION_S:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n(interrupted)")
    finally:
        mgr.stop()
        with lock:
            total = state["event_count"]
        print(f"\n✓ Stopped cleanly. Processed {total} audio frames.")

if __name__ == "__main__":
    main()
