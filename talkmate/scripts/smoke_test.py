"""
Smoke test — real WASAPI loopback capture for 15 seconds.

Run this while playing audio (e.g. a YouTube video) to confirm real
capture is working — the frame count should increase every second and
never stall.

Usage:
    cd C:\\Users\\YATHARTH\\Desktop\\TALKMATE
    python -m talkmate.scripts.smoke_test
"""

from __future__ import annotations

import sys
import threading
import time

# ── bootstrap ──────────────────────────────────────────────────────────
# Ensure the repo root is on sys.path so `talkmate` is importable when
# running this script directly (python talkmate/scripts/smoke_test.py).
import pathlib
_repo = str(pathlib.Path(__file__).resolve().parents[2])
if _repo not in sys.path:
    sys.path.insert(0, _repo)
# ───────────────────────────────────────────────────────────────────────

from talkmate.event_bus import EventBus
from talkmate.input_manager.input_manager import AudioFrame, InputManager

DURATION_S = 15


def main() -> None:
    # Shared counters updated from the audio callback thread
    lock = threading.Lock()
    state = {"frames": 0, "latest_ts": 0.0}

    bus = EventBus()

    def on_frame(frame: AudioFrame) -> None:
        with lock:
            state["frames"] += 1
            state["latest_ts"] = frame.timestamp

    bus.subscribe("AudioFrameReceived", on_frame)

    mgr = InputManager(bus, target_sample_rate=48_000, frame_duration_ms=20)

    print("Starting WASAPI loopback capture …")
    try:
        mgr.start()
    except RuntimeError as exc:
        print(f"\n[ERROR] Failed to start: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"[OK] Locked onto: {mgr.loopback_device_name}")
    print(f"  Native: {mgr._native_sr} Hz, {mgr._native_channels} ch")
    print(f"  Target: {mgr._target_sr} Hz, mono, int16")
    print(f"  Frame:  {mgr._frame_duration_ms} ms "
          f"({mgr._frame_samples} samples/frame)")
    print(f"\nCapturing for {DURATION_S}s — play some audio!\n")
    print(f"{'Elapsed':>8}  {'Frames':>8}  {'Timestamp':>12}")
    print("-" * 34)

    start = time.monotonic()
    try:
        for tick in range(1, DURATION_S + 1):
            time.sleep(1)
            with lock:
                f = state["frames"]
                ts = state["latest_ts"]
            print(f"{tick:>7}s  {f:>8}  {ts:>11.3f}s")
    except KeyboardInterrupt:
        print("\n(interrupted)")
    finally:
        mgr.stop()
        elapsed = time.monotonic() - start
        with lock:
            total = state["frames"]
        print(f"\n[OK] Stopped cleanly after {elapsed:.1f}s - {total} frames captured.")


if __name__ == "__main__":
    main()
