"""
Tests for InputManager — run with ``pytest`` (no real audio hardware needed).

Covers:
  - Frame length is always exactly frame_duration_ms (20 ms, 30 ms).
  - Stereo → mono downmix.
  - float32 → int16 conversion.
  - Resampling when native rate ≠ target rate.
  - Timestamps are monotonically increasing and start near 0.
  - EventBus.publish called exactly once per emitted frame with the
    correct event name and payload type.
"""

from __future__ import annotations

import struct
from unittest.mock import MagicMock

import numpy as np
import pytest

from talkmate.event_bus import EventBus
from talkmate.input_manager.input_manager import AudioFrame, InputManager


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Frame-length tests
# ---------------------------------------------------------------------------

class TestFrameLength:
    """Emitted frames must contain exactly frame_duration_ms of samples."""

    @pytest.mark.parametrize("frame_ms", [20, 30])
    def test_frame_sample_count(self, frame_ms: int) -> None:
        target_sr = 48_000
        expected_samples = int(target_sr * frame_ms / 1000)

        bus = EventBus()
        received: list[AudioFrame] = []
        bus.subscribe("AudioFrameReceived", received.append)

        mgr = InputManager(bus, target_sample_rate=target_sr, frame_duration_ms=frame_ms)

        # Feed enough audio for at least 2 complete frames
        feed_samples = expected_samples * 3
        raw = _make_float32_bytes(feed_samples, channels=2)
        mgr.process_raw_audio(raw, native_sr=target_sr, native_channels=2)

        assert len(received) >= 2, "Expected at least 2 frames"
        for frame in received:
            pcm = np.frombuffer(frame.pcm_bytes, dtype=np.int16)
            assert len(pcm) == expected_samples, (
                f"Expected {expected_samples} samples, got {len(pcm)}"
            )
            assert frame.sample_rate == target_sr


# ---------------------------------------------------------------------------
# Stereo → mono downmix
# ---------------------------------------------------------------------------

class TestStereoToMono:
    def test_downmix_averages_channels(self) -> None:
        """Stereo (L=0.4, R=0.8) → mono should be ≈ mean(0.4, 0.8) = 0.6."""
        target_sr = 48_000
        frame_ms = 20
        n = int(target_sr * frame_ms / 1000)  # samples per channel

        # Build stereo: L=0.4, R=0.8
        left = np.full(n, 0.4, dtype=np.float32)
        right = np.full(n, 0.8, dtype=np.float32)
        interleaved = np.column_stack([left, right]).flatten()
        raw = interleaved.tobytes()

        bus = EventBus()
        received: list[AudioFrame] = []
        bus.subscribe("AudioFrameReceived", received.append)

        mgr = InputManager(bus, target_sample_rate=target_sr, frame_duration_ms=frame_ms)
        mgr.process_raw_audio(raw, native_sr=target_sr, native_channels=2)

        assert len(received) == 1
        pcm = np.frombuffer(received[0].pcm_bytes, dtype=np.int16)
        expected_val = int(0.6 * 32767)
        # Allow ±1 for rounding
        assert np.all(np.abs(pcm.astype(np.int32) - expected_val) <= 1)


# ---------------------------------------------------------------------------
# float32 → int16 conversion
# ---------------------------------------------------------------------------

class TestFloat32ToInt16:
    def test_output_is_int16(self) -> None:
        target_sr = 48_000
        frame_ms = 20
        n = int(target_sr * frame_ms / 1000)
        raw = _make_float32_bytes(n, channels=1, value=0.25)

        bus = EventBus()
        received: list[AudioFrame] = []
        bus.subscribe("AudioFrameReceived", received.append)

        mgr = InputManager(bus, target_sample_rate=target_sr, frame_duration_ms=frame_ms)
        mgr.process_raw_audio(raw, native_sr=target_sr, native_channels=1)

        assert len(received) == 1
        pcm = np.frombuffer(received[0].pcm_bytes, dtype=np.int16)
        assert pcm.dtype == np.int16
        # 0.25 * 32767 ≈ 8191
        assert np.all(np.abs(pcm.astype(np.int32) - 8191) <= 1)

    def test_clipping(self) -> None:
        """Values outside [-1,1] must be clipped, not overflow."""
        target_sr = 48_000
        frame_ms = 20
        n = int(target_sr * frame_ms / 1000)
        raw = _make_float32_bytes(n, channels=1, value=1.5)

        bus = EventBus()
        received: list[AudioFrame] = []
        bus.subscribe("AudioFrameReceived", received.append)

        mgr = InputManager(bus, target_sample_rate=target_sr, frame_duration_ms=frame_ms)
        mgr.process_raw_audio(raw, native_sr=target_sr, native_channels=1)

        assert len(received) == 1
        pcm = np.frombuffer(received[0].pcm_bytes, dtype=np.int16)
        # Should be clipped to 32767
        assert np.all(pcm == 32767)


# ---------------------------------------------------------------------------
# Resampling
# ---------------------------------------------------------------------------

class TestResampling:
    def test_resample_44100_to_48000(self) -> None:
        """When native = 44100 and target = 48000, the output frame must
        contain exactly target_sr * frame_ms / 1000 samples."""
        native_sr = 44_100
        target_sr = 48_000
        frame_ms = 20
        expected_output_samples = int(target_sr * frame_ms / 1000)  # 960

        bus = EventBus()
        received: list[AudioFrame] = []
        bus.subscribe("AudioFrameReceived", received.append)

        mgr = InputManager(bus, target_sample_rate=target_sr, frame_duration_ms=frame_ms)

        # Feed plenty of native-rate audio to get at least one frame
        native_samples = int(native_sr * frame_ms / 1000) * 5
        raw = _make_sine_float32_bytes(native_samples, channels=2, sr=native_sr)
        mgr.process_raw_audio(raw, native_sr=native_sr, native_channels=2)

        assert len(received) >= 1
        for frame in received:
            pcm = np.frombuffer(frame.pcm_bytes, dtype=np.int16)
            assert len(pcm) == expected_output_samples

    def test_resample_96000_to_48000(self) -> None:
        """Down-sampling from 96 kHz to 48 kHz."""
        native_sr = 96_000
        target_sr = 48_000
        frame_ms = 20
        expected = int(target_sr * frame_ms / 1000)  # 960

        bus = EventBus()
        received: list[AudioFrame] = []
        bus.subscribe("AudioFrameReceived", received.append)

        mgr = InputManager(bus, target_sample_rate=target_sr, frame_duration_ms=frame_ms)

        native_samples = int(native_sr * frame_ms / 1000) * 5
        raw = _make_sine_float32_bytes(native_samples, channels=2, sr=native_sr)
        mgr.process_raw_audio(raw, native_sr=native_sr, native_channels=2)

        assert len(received) >= 1
        for frame in received:
            pcm = np.frombuffer(frame.pcm_bytes, dtype=np.int16)
            assert len(pcm) == expected


# ---------------------------------------------------------------------------
# Timestamps
# ---------------------------------------------------------------------------

class TestTimestamps:
    def test_monotonically_increasing_from_zero(self) -> None:
        target_sr = 48_000
        frame_ms = 20

        bus = EventBus()
        received: list[AudioFrame] = []
        bus.subscribe("AudioFrameReceived", received.append)

        mgr = InputManager(bus, target_sample_rate=target_sr, frame_duration_ms=frame_ms)

        n = int(target_sr * frame_ms / 1000) * 5
        raw = _make_float32_bytes(n, channels=2)
        mgr.process_raw_audio(raw, native_sr=target_sr, native_channels=2)

        assert len(received) >= 3
        # First timestamp should be 0.0
        assert received[0].timestamp == pytest.approx(0.0)

        for i in range(1, len(received)):
            assert received[i].timestamp > received[i - 1].timestamp, (
                f"Timestamp {received[i].timestamp} is not > {received[i-1].timestamp}"
            )

    def test_timestamp_step_matches_frame_duration(self) -> None:
        target_sr = 48_000
        frame_ms = 30
        step = frame_ms / 1000.0

        bus = EventBus()
        received: list[AudioFrame] = []
        bus.subscribe("AudioFrameReceived", received.append)

        mgr = InputManager(bus, target_sample_rate=target_sr, frame_duration_ms=frame_ms)

        n = int(target_sr * frame_ms / 1000) * 4
        raw = _make_float32_bytes(n, channels=1)
        mgr.process_raw_audio(raw, native_sr=target_sr, native_channels=1)

        for i in range(1, len(received)):
            delta = received[i].timestamp - received[i - 1].timestamp
            assert delta == pytest.approx(step, abs=1e-9)


# ---------------------------------------------------------------------------
# EventBus integration
# ---------------------------------------------------------------------------

class TestEventBusPublish:
    def test_publish_called_once_per_frame(self) -> None:
        target_sr = 48_000
        frame_ms = 20
        n_frames = 4

        bus = EventBus()
        spy = MagicMock()
        bus.subscribe("AudioFrameReceived", spy)

        mgr = InputManager(bus, target_sample_rate=target_sr, frame_duration_ms=frame_ms)

        samples = int(target_sr * frame_ms / 1000) * n_frames
        raw = _make_float32_bytes(samples, channels=2)
        mgr.process_raw_audio(raw, native_sr=target_sr, native_channels=2)

        assert spy.call_count == n_frames

    def test_publish_payload_is_audio_frame(self) -> None:
        target_sr = 48_000
        frame_ms = 20

        bus = EventBus()
        spy = MagicMock()
        bus.subscribe("AudioFrameReceived", spy)

        mgr = InputManager(bus, target_sample_rate=target_sr, frame_duration_ms=frame_ms)

        n = int(target_sr * frame_ms / 1000)
        raw = _make_float32_bytes(n, channels=2)
        mgr.process_raw_audio(raw, native_sr=target_sr, native_channels=2)

        assert spy.call_count == 1
        payload = spy.call_args[0][0]
        assert isinstance(payload, AudioFrame)
        assert payload.sample_rate == target_sr
        assert isinstance(payload.pcm_bytes, bytes)
        assert isinstance(payload.timestamp, float)

    def test_no_partial_frames_emitted(self) -> None:
        """If we feed less than one frame's worth, nothing should be published."""
        target_sr = 48_000
        frame_ms = 20
        frame_samples = int(target_sr * frame_ms / 1000)  # 960

        bus = EventBus()
        spy = MagicMock()
        bus.subscribe("AudioFrameReceived", spy)

        mgr = InputManager(bus, target_sample_rate=target_sr, frame_duration_ms=frame_ms)

        # Feed half a frame
        raw = _make_float32_bytes(frame_samples // 2, channels=2)
        mgr.process_raw_audio(raw, native_sr=target_sr, native_channels=2)

        assert spy.call_count == 0
