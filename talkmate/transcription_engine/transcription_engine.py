from __future__ import annotations

import gc
import logging
import queue
import sys
import threading
import time
from typing import Optional

from talkmate.event_bus import EventBus
from .whisper_transcriber import WhisperTranscriber

logger = logging.getLogger("talkmate.transcription_engine")


class TranscriptionEngine:
    """
    Subscribes to: SpeakerDetected (final), SpeakerActive (partial)
    Publishes: TranscriptionCompleted, EngineStatusUpdate
    """

    def __init__(
        self,
        event_bus: EventBus,
        initial_model: str = "medium.en",
        initial_device: str = "auto",
    ):
        self._bus = event_bus
        self._current_model = initial_model
        self._current_device = initial_device
        self.enabled = True

        self._lock = threading.Lock()
        self._is_transcribing = False

        print(f"  [TXT] ⚡ Loading Whisper model: {self._current_model} on {self._current_device}...")
        self._transcriber: Optional[WhisperTranscriber] = WhisperTranscriber(
            model_size=self._current_model, device=self._current_device
        )
        print(f"  [TXT] ✓ Whisper model loaded successfully!")

        self._queue: queue.Queue[str] = queue.Queue()
        self._pending: dict[str, tuple[dict, str]] = {}  # uid -> (payload, status)

        self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker_thread.start()

        self._bus.subscribe("SpeakerDetected", lambda p: self._on_speaker_event(p, "final"))
        self._bus.subscribe("SpeakerActive", lambda p: self._on_speaker_event(p, "partial"))
        self._bus.subscribe("SettingsChanged", self.apply_settings)

    def apply_settings(self, settings: dict) -> None:
        if "subtitles_enabled" in settings:
            new_enabled = bool(settings["subtitles_enabled"])
            if new_enabled != self.enabled:
                self.enabled = new_enabled
                if not self.enabled:
                    print("  [TXT] ⚡ Subtitles disabled, unloading Whisper model to free memory...")
                    with self._lock:
                        self._transcriber = None
                    gc.collect()
                    try:
                        import torch
                        if torch.cuda.is_available():
                            torch.cuda.empty_cache()
                    except ImportError:
                        pass
                    self._bus.publish(
                        "EngineStatusUpdate",
                        {"engine": "transcription", "status": "unloaded", "message": "Subtitles Disabled. GPU Memory Freed."},
                    )
                    return
                else:
                    self._reload_model(self._current_model, self._current_device)
                    return

        model = settings.get("whisper_model", self._current_model)
        device = settings.get("compute_device", self._current_device)

        if self.enabled and (model != self._current_model or device != self._current_device or self._transcriber is None):
            self._reload_model(model, device)

    def _reload_model(self, model: str, device: str) -> None:
        self._bus.publish(
            "EngineStatusUpdate",
            {"engine": "transcription", "status": "loading", "message": f"Loading {model}... Please wait."},
        )
        print(f"  [TXT] ⚡ Loading Whisper model: {model} on {device}...")
        try:
            with self._lock:
                self._current_model = model
                self._current_device = device
                self._transcriber = WhisperTranscriber(model_size=model, device=device)
            
            info = self._transcriber.get_info()
            if info["fallback_occurred"]:
                status_msg = f"Adaptive fallback: '{info['model_size']}' on {info['device_name']} ({info['compute_type'].upper()})"
            else:
                status_msg = f"Subtitles ready ({info['model_size']} on {info['device_name']} • {info['compute_type'].upper()})!"
            
            print(f"  [TXT] ✓ Whisper model active: {status_msg}")
            self._bus.publish(
                "EngineStatusUpdate",
                {
                    "engine": "transcription",
                    "status": "ready",
                    "message": status_msg,
                    "model_info": info,
                },
            )
        except Exception as e:
            logger.error("Failed to reload Whisper model: %s", e, exc_info=True)
            self._bus.publish(
                "EngineStatusUpdate",
                {"engine": "transcription", "status": "error", "message": f"Failed to load {model}: {e}"},
            )

    def _on_speaker_event(self, payload: dict, status: str) -> None:
        if not self.enabled:
            return

        try:
            uid = payload.get("utterance_id", "unknown")

            # Drop redundant live partials when queue is busy or GPU is currently transcribing
            if status == "partial" and (self._queue.qsize() > 0 or self._is_transcribing):
                return

            with self._lock:
                self._pending[uid] = (payload, status)
            self._queue.put(uid)
        except Exception as e:
            logger.error("Error queueing transcription: %s", e)

    def _worker_loop(self) -> None:
        while True:
            try:
                uid = self._queue.get()
                with self._lock:
                    if uid not in self._pending:
                        continue
                    payload, status = self._pending.pop(uid)

                self._is_transcribing = True
                try:
                    self._process(payload, status)
                finally:
                    self._is_transcribing = False
            except Exception as e:
                logger.error("Error in transcription worker loop: %s", e, exc_info=True)

    def _process(self, payload: dict, status: str) -> None:
        try:
            with self._lock:
                transcriber = self._transcriber

            if transcriber is None:
                return

            spk_id = payload["speaker_id"]
            spk_name = payload["speaker_name"]
            pcm_bytes = payload["pcm_bytes"]
            sr = payload["sample_rate"]
            start_ts = payload["start_time"]
            utterance_id = payload.get("utterance_id", "unknown")

            samples = len(pcm_bytes) // 2
            duration = samples / sr
            end_ts = start_ts + duration

            start_proc = time.time()
            text, confidence, words = transcriber.transcribe(pcm_bytes, sr)
            end_proc = time.time()

            if text.strip():
                result = {
                    "utterance_id": utterance_id,
                    "speaker_id": spk_id,
                    "speaker_name": spk_name,
                    "text": text,
                    "confidence": confidence,
                    "words": words,
                    "start_time": start_ts,
                    "end_time": end_ts,
                    "status": status,
                    "pcm_bytes": pcm_bytes,
                    "sample_rate": sr,
                }

                gpu_time = end_proc - start_proc
                if status == "final":
                    print(f"  [TXT] FINAL   [{spk_id}] (audio:{duration:.1f}s inference:{gpu_time:.2f}s): {text.strip()}")
                else:
                    print(
                        f"  [TXT] PARTIAL [{spk_id}] (audio:{duration:.1f}s inference:{gpu_time:.2f}s): {text.strip()}"[:100].ljust(100),
                        end="\r",
                    )

                self._bus.publish("TranscriptionCompleted", result)
                if status == "final":
                    print()
        except Exception as e:
            logger.error("Error in TranscriptionEngine _process: %s", e, exc_info=True)
