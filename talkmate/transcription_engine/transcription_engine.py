import sys
import threading
import queue

from talkmate.event_bus import EventBus
from .whisper_transcriber import WhisperTranscriber

class TranscriptionEngine:
    """
    Subscribes to: SpeakerDetected
    Publishes: TranscriptionCompleted
    
    Offloads heavy Whisper inference to a background thread so it 
    never blocks the real-time EventBus. Drops stale partial updates for lower latency.
    """
    def __init__(self, event_bus: EventBus):
        self._bus = event_bus
        self._current_model = "medium.en"
        self._current_device = "auto"
        # Using medium.en on GPU for maximum accuracy with perfect real-time streaming!
        self._transcriber = WhisperTranscriber(model_size=self._current_model, device=self._current_device)
        
        self._queue = queue.Queue()
        self._pending = {} # utterance_id -> (payload, status)
        self._lock = threading.Lock()
        
        self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker_thread.start()
        
        # Subscribe to both live (partial) and final events
        self._bus.subscribe("SpeakerDetected", lambda p: self._on_speaker_event(p, "final"))
        self._bus.subscribe("SpeakerActive", lambda p: self._on_speaker_event(p, "partial"))
        self._bus.subscribe("SettingsChanged", self.apply_settings)

    def apply_settings(self, settings: dict) -> None:
        was_enabled = getattr(self, "enabled", True)
        if "subtitles_enabled" in settings:
            self.enabled = settings["subtitles_enabled"]
            
        model = settings.get("whisper_model", self._current_model)
        device = settings.get("compute_device", self._current_device)
        
        model_changed = (model != self._current_model or device != self._current_device)
        self._current_model = model
        self._current_device = device
        
        if not getattr(self, "enabled", True):
            if getattr(self, "_transcriber", None) is not None:
                print("  [TXT] ⚡ Unloading Whisper model to free memory...")
                with self._lock:
                    self._transcriber = None
                
                # Force garbage collection to reclaim VRAM immediately
                import gc
                gc.collect()
                try:
                    import torch
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                except ImportError:
                    pass
                self._bus.publish("EngineStatusUpdate", {"engine": "transcription", "status": "unloaded", "message": "Subtitles Disabled. GPU Memory Freed."})
        else:
            if not was_enabled or model_changed or getattr(self, "_transcriber", None) is None:
                self._bus.publish("EngineStatusUpdate", {"engine": "transcription", "status": "loading", "message": "Loading AI Model... Please wait."})
                print(f"  [TXT] ⚡ Loading Whisper model: {model} on {device}...")
                with self._lock:
                    self._transcriber = WhisperTranscriber(model_size=model, device=device)
                print(f"  [TXT] ✓ Whisper model loaded successfully!")
                self._bus.publish("EngineStatusUpdate", {"engine": "transcription", "status": "ready", "message": "Subtitles are ready!"})


    def _on_speaker_event(self, payload: dict, status: str) -> None:
        """Queues the payload and drops older pending partials for the same utterance."""
        if not getattr(self, "enabled", True):
            return
            
        try:
            uid = payload.get("utterance_id", "unknown")
            
            # --- STRICT GPU DUTY-CYCLE LIMITER ---
            # qsize() is 0 while the GPU is transcribing! So we must track exactly when it's busy.
            # If the GPU is actively doing math, drop live partials! This guarantees the GPU
            # never runs at 100% capacity on redundant partials and easily keeps up with final chunks.
            if status == "partial" and (self._queue.qsize() > 0 or getattr(self, "_is_transcribing", False)):
                return
                
            with self._lock:
                self._pending[uid] = (payload, status)
            self._queue.put(uid)
        except Exception as e:
            import traceback
            print(f"Error queueing transcription: {e}", file=sys.stderr)
            traceback.print_exc()

    def _worker_loop(self):
        while True:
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

    def _process(self, payload: dict, status: str) -> None:
        try:
            spk_id = payload["speaker_id"]
            spk_name = payload["speaker_name"]
            pcm_bytes = payload["pcm_bytes"]
            sr = payload["sample_rate"]
            start_ts = payload["start_time"]
            utterance_id = payload.get("utterance_id", "unknown")
            
            samples = len(pcm_bytes) // 2
            duration = samples / sr
            end_ts = start_ts + duration
            
            import time
            start_proc = time.time()
            text, confidence, words = self._transcriber.transcribe(pcm_bytes, sr)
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
                    "sample_rate": sr
                }
                
                # --- DETAILED LOGGING ---
                gpu_time = end_proc - start_proc
                if status == "final":
                    print(f"  [TXT] FINAL   [{spk_id}] (audio:{duration:.1f}s gpu:{gpu_time:.2f}s): {text.strip()}")
                else:
                    # Print partials on the same line to reduce terminal spam, using \r
                    print(f"  [TXT] PARTIAL [{spk_id}] (audio:{duration:.1f}s gpu:{gpu_time:.2f}s): {text.strip()}"[:100].ljust(100), end="\r")
                    
                self._bus.publish("TranscriptionCompleted", result)
                if status == "final":
                    print() # Clear the partial carriage return
                
        except Exception as e:
            import traceback
            print(f"Error in TranscriptionEngine thread: {e}", file=sys.stderr)
            traceback.print_exc()
