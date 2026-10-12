"""
Tests for InputManager — run with standard unittest.
No real audio hardware needed.
"""

from __future__ import annotations

import struct
import unittest
from unittest.mock import MagicMock

import numpy as np

from talkmate.event_bus import EventBus
from talkmate.input_manager.input_manager import AudioFrame, InputManager


def _make_float32_bytes(
    samples_per_channel: int,
    channels: int = 2,
    value: float = 0.5,
) -> bytes:
    """Create raw float32 bytes with *channels* interleaved."""
    total = samples_per_channel * channels
    return struct.pack(f"<{total}f", *([value] * total))


def _make_sine_float32_bytes(
    samples_per_channel: int,
    channels: int = 2,
    freq: float = 440.0,
    sr: int = 48_000,
) -> bytes:
    """Create a sine-wave in float32 interleaved format."""
    t = np.arange(samples_per_channel, dtype=np.float32) / sr
    mono = (np.sin(2 * np.pi * freq * t) * 0.5).astype(np.float32)
    interleaved = np.column_stack([mono] * channels).flatten()
    return interleaved.tobytes()


class TestInputManager(unittest.TestCase):
    def test_frame_sample_count_20ms(self) -> None:
        target_sr = 48_000
        frame_ms = 20
        expected_samples = int(target_sr * frame_ms / 1000)

        bus = EventBus()
        mgr = InputManager(bus, target_sample_rate=target_sr, frame_duration_ms=frame_ms)

        feed_samples = expected_samples * 3
        raw = _make_float32_bytes(feed_samples, channels=2)
        mgr.process_raw_audio(raw, native_sr=target_sr, native_channels=2)

        # Drain queue directly
        received = []
        while not mgr._publish_queue.empty():
            received.append(mgr._publish_queue.get_nowait())

        self.assertGreaterEqual(len(received), 2)
        for frame in received:
            pcm = np.frombuffer(frame.pcm_bytes, dtype=np.int16)
            self.assertEqual(len(pcm), expected_samples)
            self.assertEqual(frame.sample_rate, target_sr)

    def test_downmix_averages_channels(self) -> None:
        target_sr = 48_000
        frame_ms = 20
        n = int(target_sr * frame_ms / 1000)

        left = np.full(n, 0.4, dtype=np.float32)
        right = np.full(n, 0.8, dtype=np.float32)
        interleaved = np.column_stack([left, right]).flatten()
        raw = interleaved.tobytes()

        bus = EventBus()
        mgr = InputManager(bus, target_sample_rate=target_sr, frame_duration_ms=frame_ms)
        mgr.process_raw_audio(raw, native_sr=target_sr, native_channels=2)

        received = []
        while not mgr._publish_queue.empty():
            received.append(mgr._publish_queue.get_nowait())

        self.assertEqual(len(received), 1)
        pcm = np.frombuffer(received[0].pcm_bytes, dtype=np.int16)
        expected_val = int(0.6 * 32767)
        self.assertTrue(np.all(np.abs(pcm.astype(np.int32) - expected_val) <= 1))

    def test_clipping(self) -> None:
        target_sr = 48_000
        frame_ms = 20
        n = int(target_sr * frame_ms / 1000)
        raw = _make_float32_bytes(n, channels=1, value=1.5)

        bus = EventBus()
        mgr = InputManager(bus, target_sample_rate=target_sr, frame_duration_ms=frame_ms)
        mgr.process_raw_audio(raw, native_sr=target_sr, native_channels=1)

        received = []
        while not mgr._publish_queue.empty():
            received.append(mgr._publish_queue.get_nowait())

        self.assertEqual(len(received), 1)
        pcm = np.frombuffer(received[0].pcm_bytes, dtype=np.int16)
        self.assertTrue(np.all(pcm == 32767))

    def test_resampling(self) -> None:
        native_sr = 44_100
        target_sr = 48_000
        frame_ms = 20
        expected = int(target_sr * frame_ms / 1000)

        bus = EventBus()
        mgr = InputManager(bus, target_sample_rate=target_sr, frame_duration_ms=frame_ms)

        native_samples = int(native_sr * frame_ms / 1000) * 5
        raw = _make_sine_float32_bytes(native_samples, channels=2, sr=native_sr)
        mgr.process_raw_audio(raw, native_sr=native_sr, native_channels=2)

        received = []
        while not mgr._publish_queue.empty():
            received.append(mgr._publish_queue.get_nowait())

        self.assertGreaterEqual(len(received), 1)
        for frame in received:
            pcm = np.frombuffer(frame.pcm_bytes, dtype=np.int16)
            self.assertEqual(len(pcm), expected)

    def test_timestamps_monotonically_increasing(self) -> None:
        target_sr = 48_000
        frame_ms = 20

        bus = EventBus()
        mgr = InputManager(bus, target_sample_rate=target_sr, frame_duration_ms=frame_ms)

        n = int(target_sr * frame_ms / 1000) * 5
        raw = _make_float32_bytes(n, channels=2)
        mgr.process_raw_audio(raw, native_sr=target_sr, native_channels=2)

        received = []
        while not mgr._publish_queue.empty():
            received.append(mgr._publish_queue.get_nowait())

        self.assertGreaterEqual(len(received), 3)
        self.assertAlmostEqual(received[0].timestamp, 0.0, places=5)
        for i in range(1, len(received)):
            self.assertGreater(received[i].timestamp, received[i - 1].timestamp)


if __name__ == "__main__":
    unittest.main()
