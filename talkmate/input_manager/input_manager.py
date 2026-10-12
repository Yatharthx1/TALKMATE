"""
Input Manager — captures system audio via WASAPI loopback on Windows.

Reads audio from the default or selected output device's loopback, converts to mono
16-bit PCM at a configurable sample rate, buffers into exact fixed-size
frames, and publishes each frame as an "AudioFrameReceived" event on the
EventBus.

Also includes an active silence generator so WASAPI loopback pausing never freezes
the downstream processing pipeline.
"""

from __future__ import annotations

import logging
import queue
import threading
import time
from dataclasses import dataclass
from typing import Optional

import numpy as np

try:
    import pyaudiowpatch as pyaudio  # type: ignore[import-untyped]
except ImportError:
    try:
        import pyaudio  # type: ignore[import-untyped]
    except ImportError:  # allow tests to run without real hardware
        pyaudio = None  # type: ignore[assignment]

from talkmate.event_bus import EventBus

logger = logging.getLogger("talkmate.input_manager")


# ---------------------------------------------------------------------------
# Data class for a single emitted audio frame
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AudioFrame:
    """Payload published with every ``AudioFrameReceived`` event."""
    pcm_bytes: bytes          # mono, 16-bit PCM
    timestamp: float          # seconds since capture start
    sample_rate: int          # Hz


# ---------------------------------------------------------------------------
# Input Manager
# ---------------------------------------------------------------------------

class InputManager:
    """Capture system and/or mic audio and emit fixed-size frames."""

    def __init__(
        self,
        event_bus: EventBus,
        target_sample_rate: int = 48_000,
        frame_duration_ms: int = 20,
    ) -> None:
        self._bus = event_bus
        self._target_sr = target_sample_rate
        self._frame_duration_ms = frame_duration_ms
        self._loopback_device_name = "Dual Audio Engine"
        self._audio_device_setting = "default"

        self._pa: Optional[object] = None

        self._sys_stream: Optional[object] = None
        self._sys_native_sr = 0
        self._sys_native_channels = 0
        self._sys_buffer = np.empty(0, dtype=np.int16)
        self._last_sys_callback_time: float = 0.0

        self._mic_stream: Optional[object] = None
        self._mic_native_sr = 0
        self._mic_native_channels = 0
        self._mic_buffer = np.empty(0, dtype=np.int16)

        self._frame_samples = int(self._target_sr * self._frame_duration_ms / 1000)

        self._capture_start: float = 0.0
        self._frames_emitted: int = 0
        self._running: bool = False

        self._mic_enabled = False
        self._system_enabled = True

        self._publish_queue: queue.Queue[AudioFrame] = queue.Queue(maxsize=1000)
        self._publish_thread: Optional[threading.Thread] = None
        self._watchdog_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

        self._bus.subscribe("SettingsChanged", self.apply_settings)

    @property
    def loopback_device_name(self) -> str:
        return self._loopback_device_name

    @property
    def _native_sr(self) -> int:
        return self._sys_native_sr or self._target_sr

    @property
    def _native_channels(self) -> int:
        return self._sys_native_channels or 2

    def apply_settings(self, settings: dict) -> None:
        mic_changed = "mic_enabled" in settings and settings["mic_enabled"] != self._mic_enabled
        sys_changed = "system_enabled" in settings and settings["system_enabled"] != self._system_enabled
        dev_changed = "audio_device" in settings and str(settings["audio_device"]) != str(self._audio_device_setting)

        if mic_changed or sys_changed or dev_changed:
            self._mic_enabled = settings.get("mic_enabled", self._mic_enabled)
            self._system_enabled = settings.get("system_enabled", self._system_enabled)
            if "audio_device" in settings:
                self._audio_device_setting = str(settings["audio_device"])

            if self._running:
                print(
                    f"  [AUD] Hot-reloading Audio Streams (Mic: {self._mic_enabled}, "
                    f"System: {self._system_enabled}, Device: {self._audio_device_setting})..."
                )
                self._restart_streams()
                print("  [AUD] [OK] Audio Streams reloaded!")

    def start(self) -> None:
        if pyaudio is None:
            raise RuntimeError("PyAudioWPatch is not installed")
        self._pa = pyaudio.PyAudio()

        self._frames_emitted = 0
        self._capture_start = time.monotonic()
        self._running = True
        self._last_sys_callback_time = time.monotonic()

        self._publish_thread = threading.Thread(target=self._publish_worker, daemon=True)
        self._publish_thread.start()

        self._watchdog_thread = threading.Thread(target=self._silence_watchdog, daemon=True)
        self._watchdog_thread.start()

        self._restart_streams()

    def _restart_streams(self) -> None:
        with self._lock:
            # Stop existing
            if self._sys_stream:
                try:
                    self._sys_stream.stop_stream()
                except Exception:
                    pass
                try:
                    self._sys_stream.close()
                except Exception:
                    pass
                self._sys_stream = None

            if self._mic_stream:
                try:
                    self._mic_stream.stop_stream()
                except Exception:
                    pass
                try:
                    self._mic_stream.close()
                except Exception:
                    pass
                self._mic_stream = None

            self._sys_buffer = np.empty(0, dtype=np.int16)
            self._mic_buffer = np.empty(0, dtype=np.int16)

            sys_started = False
            if self._system_enabled and self._pa is not None:
                try:
                    wasapi_info = self._pa.get_host_api_info_by_type(pyaudio.paWASAPI)
                    default_output_idx = wasapi_info["defaultOutputDevice"]
                    default_output_info = self._pa.get_device_info_by_index(default_output_idx)
                    default_name = default_output_info.get("name", "")

                    target_name = default_name
                    if self._audio_device_setting not in ("default", "-1", ""):
                        try:
                            idx = int(self._audio_device_setting)
                            if 0 <= idx < self._pa.get_device_count():
                                dev = self._pa.get_device_info_by_index(idx)
                                target_name = dev.get("name", default_name)
                        except (ValueError, TypeError):
                            pass

                    loopback_device = None

                    # 1. Match loopback device by target name
                    for i in range(self._pa.get_device_count()):
                        dev = self._pa.get_device_info_by_index(i)
                        if dev.get("isLoopbackDevice") and dev.get("name", "").startswith(target_name):
                            loopback_device = dev
                            break

                    # 2. Fallback to default output loopback
                    if not loopback_device and target_name != default_name:
                        for i in range(self._pa.get_device_count()):
                            dev = self._pa.get_device_info_by_index(i)
                            if dev.get("isLoopbackDevice") and dev.get("name", "").startswith(default_name):
                                loopback_device = dev
                                break

                    # 3. Fallback to get_default_wasapi_loopback
                    if not loopback_device and hasattr(self._pa, "get_default_wasapi_loopback"):
                        try:
                            loopback_device = self._pa.get_default_wasapi_loopback()
                        except Exception:
                            pass

                    # 4. Fallback to any loopback device
                    if not loopback_device:
                        for i in range(self._pa.get_device_count()):
                            dev = self._pa.get_device_info_by_index(i)
                            if dev.get("isLoopbackDevice"):
                                loopback_device = dev
                                break

                    if loopback_device:
                        self._loopback_device_name = loopback_device.get("name", "WASAPI Loopback")
                        self._sys_native_sr = int(loopback_device.get("defaultSampleRate", 48000))
                        self._sys_native_channels = int(loopback_device.get("maxInputChannels", 2))
                        native_frame_samples = int(self._sys_native_sr * self._frame_duration_ms / 1000)

                        self._sys_stream = self._pa.open(
                            format=pyaudio.paFloat32,
                            channels=self._sys_native_channels,
                            rate=self._sys_native_sr,
                            input=True,
                            input_device_index=int(loopback_device["index"]),
                            frames_per_buffer=native_frame_samples,
                            stream_callback=self._sys_callback,
                        )
                        self._last_sys_callback_time = time.monotonic()
                        try:
                            self._sys_stream.start_stream()
                        except Exception:
                            pass
                        sys_started = True
                        print(
                            f"  [AUD] [OK] Locked onto loopback: {self._loopback_device_name} "
                            f"({self._sys_native_sr} Hz, {self._sys_native_channels} ch)"
                        )
                except Exception as e:
                    print(f"  [AUD] Warning starting system audio loopback: {e}")

            self._system_enabled = sys_started

            # Fallback: if system loopback is disabled or failed, auto-enable mic so capture works on any device
            should_start_mic = self._mic_enabled or (not sys_started and self._pa is not None)

            mic_started = False
            if should_start_mic and self._pa is not None:
                try:
                    default_input = self._pa.get_default_input_device_info()
                    self._mic_native_sr = int(default_input["defaultSampleRate"])
                    self._mic_native_channels = int(default_input["maxInputChannels"])
                    native_frame_samples = int(self._mic_native_sr * self._frame_duration_ms / 1000)

                    self._mic_stream = self._pa.open(
                        format=pyaudio.paFloat32,
                        channels=self._mic_native_channels,
                        rate=self._mic_native_sr,
                        input=True,
                        input_device_index=int(default_input["index"]),
                        frames_per_buffer=native_frame_samples,
                        stream_callback=self._mic_callback,
                    )
                    try:
                        self._mic_stream.start_stream()
                    except Exception:
                        pass
                    mic_started = True
                    print(
                        f"  [AUD] [OK] Locked onto microphone: {default_input.get('name')} "
                        f"({self._mic_native_sr} Hz, {self._mic_native_channels} ch)"
                    )
                except Exception as e:
                    print(f"  [AUD] Warning starting microphone: {e}")

            self._mic_enabled = mic_started

    def stop(self) -> None:
        self._running = False
        with self._lock:
            if self._sys_stream:
                try:
                    self._sys_stream.stop_stream()
                except Exception:
                    pass
                try:
                    self._sys_stream.close()
                except Exception:
                    pass
                self._sys_stream = None
            if self._mic_stream:
                try:
                    self._mic_stream.stop_stream()
                except Exception:
                    pass
                try:
                    self._mic_stream.close()
                except Exception:
                    pass
                self._mic_stream = None
            if self._pa:
                try:
                    self._pa.terminate()
                except Exception:
                    pass
                self._pa = None

    def _publish_worker(self) -> None:
        while self._running or not self._publish_queue.empty():
            try:
                frame = self._publish_queue.get(timeout=0.1)
                self._bus.publish("AudioFrameReceived", frame)
            except queue.Empty:
                continue
            except Exception as e:
                pass

    def _silence_watchdog(self) -> None:
        """
        Windows WASAPI loopback stops generating callback packets when audio is silent.
        This watchdog detects silence starvation and injects zero-amplitude frames so the
        clock and downstream VAD / speaker flush state machines continue seamlessly.
        """
        interval = self._frame_duration_ms / 1000.0
        while self._running:
            time.sleep(interval)
            if not self._running:
                break

            if self._system_enabled:
                now = time.monotonic()
                if (now - self._last_sys_callback_time) > (interval * 1.75):
                    with self._lock:
                        if (now - self._last_sys_callback_time) > (interval * 1.75):
                            silence = np.zeros(self._frame_samples, dtype=np.int16)
                            self._sys_buffer = np.concatenate([self._sys_buffer, silence])
                            self._last_sys_callback_time = now
                            self._try_mix_and_emit()

    def _sys_callback(self, in_data, frame_count, time_info, status):
        if not self._running:
            return (None, pyaudio.paComplete)
        self._last_sys_callback_time = time.monotonic()
        mono = self._convert_to_mono_int16(in_data, self._sys_native_channels)
        if self._sys_native_sr != self._target_sr:
            mono = self._resample(mono, self._sys_native_sr)

        with self._lock:
            self._sys_buffer = np.concatenate([self._sys_buffer, mono])
            self._try_mix_and_emit()
        return (None, pyaudio.paContinue)

    def _mic_callback(self, in_data, frame_count, time_info, status):
        if not self._running:
            return (None, pyaudio.paComplete)
        mono = self._convert_to_mono_int16(in_data, self._mic_native_channels)
        if self._mic_native_sr != self._target_sr:
            mono = self._resample(mono, self._mic_native_sr)

        with self._lock:
            self._mic_buffer = np.concatenate([self._mic_buffer, mono])
            self._try_mix_and_emit()
        return (None, pyaudio.paContinue)

    def process_raw_audio(self, raw_bytes: bytes, native_sr: int, native_channels: int) -> None:
        """Feeds raw audio directly into the pipeline (used for tests & offline feeds)."""
        mono = self._convert_to_mono_int16(raw_bytes, native_channels)
        if native_sr != self._target_sr:
            mono = self._resample(mono, native_sr)
        with self._lock:
            self._sys_buffer = np.concatenate([self._sys_buffer, mono])
            self._try_mix_and_emit()

    def _try_mix_and_emit(self) -> None:
        max_buffer_samples = self._target_sr * 5
        if len(self._sys_buffer) > max_buffer_samples:
            self._sys_buffer = self._sys_buffer[-max_buffer_samples:]
        if len(self._mic_buffer) > max_buffer_samples:
            self._mic_buffer = self._mic_buffer[-max_buffer_samples:]

        if self._mic_enabled and self._system_enabled:
            sys_len = len(self._sys_buffer)
            mic_len = len(self._mic_buffer)

            if mic_len > sys_len + self._frame_samples:
                padding = np.zeros(mic_len - sys_len, dtype=np.int16)
                self._sys_buffer = np.concatenate([self._sys_buffer, padding])
            elif sys_len > mic_len + self._frame_samples:
                padding = np.zeros(sys_len - mic_len, dtype=np.int16)
                self._mic_buffer = np.concatenate([self._mic_buffer, padding])

        while True:
            has_sys = self._system_enabled and len(self._sys_buffer) >= self._frame_samples
            has_mic = self._mic_enabled and len(self._mic_buffer) >= self._frame_samples

            can_emit = False
            if self._system_enabled and self._mic_enabled:
                can_emit = has_sys and has_mic
            elif self._system_enabled:
                can_emit = has_sys
            elif self._mic_enabled:
                can_emit = has_mic

            if not can_emit:
                break

            out = np.zeros(self._frame_samples, dtype=np.int32)
            if self._system_enabled:
                out += self._sys_buffer[: self._frame_samples]
                self._sys_buffer = self._sys_buffer[self._frame_samples :]
            if self._mic_enabled:
                out += self._mic_buffer[: self._frame_samples]
                self._mic_buffer = self._mic_buffer[self._frame_samples :]

            out = np.clip(out, -32768, 32767).astype(np.int16)
            timestamp = self._frames_emitted * self._frame_duration_ms / 1000.0
            self._frames_emitted += 1

            frame = AudioFrame(pcm_bytes=out.tobytes(), timestamp=timestamp, sample_rate=self._target_sr)
            try:
                self._publish_queue.put_nowait(frame)
            except queue.Full:
                try:
                    self._publish_queue.get_nowait()
                except queue.Empty:
                    pass
                self._publish_queue.put_nowait(frame)

    def _convert_to_mono_int16(self, raw_bytes: bytes, channels: int) -> np.ndarray:
        if not raw_bytes:
            return np.empty(0, dtype=np.int16)
        samples = np.frombuffer(raw_bytes, dtype=np.float32)
        if channels > 1:
            samples = samples.reshape(-1, channels).mean(axis=1)
        samples = np.clip(samples, -1.0, 1.0)
        return (samples * 32767).astype(np.int16)

    def _resample(self, samples: np.ndarray, native_sr: int) -> np.ndarray:
        if len(samples) == 0:
            return samples
        ratio = self._target_sr / native_sr
        target_len = int(len(samples) * ratio)
        if target_len == 0:
            return np.empty(0, dtype=np.int16)
        indices = np.linspace(0, len(samples) - 1, target_len)
        return np.interp(indices, np.arange(len(samples)), samples.astype(np.float64)).astype(np.int16)
