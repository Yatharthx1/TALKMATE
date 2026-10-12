import sys
import threading
import numpy as np

from talkmate.event_bus import EventBus
from talkmate.input_manager.input_manager import AudioFrame

from .embedding_model import VoiceEmbedder
from .speaker_registry import SpeakerRegistry

class SpeakerEngine:
    """
    Subscribes to: AudioFrameReceived, AudioAnalysisCompleted
    Publishes: SpeakerDetected
    """
    def __init__(self, event_bus: EventBus):
        self._bus = event_bus
        self._embedder = VoiceEmbedder()
        self._registry = SpeakerRegistry()
        self.enabled = True
        
        self._lock = threading.Lock()
        
        # Buffers to synchronize incoming frames with their metadata
        self._pending_frames: dict[float, AudioFrame] = {}
        self._pending_metadata: dict[float, dict] = {}
        
        # Audio accumulator for the current speaker segment
        self._current_segment: list[AudioFrame] = []
        self._speech_frames: list[AudioFrame] = []  # Only actual speech frames (no silence)
        self._segment_start_time = 0.0
        self._current_utterance_id = None
        self._current_speaker_id = None
        self._current_speaker_name = None
        
        self._bus.subscribe("AudioFrameReceived", self._on_audio_frame)
        self._bus.subscribe("AudioAnalysisCompleted", self._on_metadata)
        self._bus.subscribe("SettingsChanged", self.apply_settings)

    def apply_settings(self, settings: dict) -> None:
        if "speaker_detection" in settings:
            self.enabled = settings["speaker_detection"]
        if "compute_device" in settings and hasattr(self, "_embedder") and self._embedder is not None:
            dev = settings["compute_device"]
            if getattr(self._embedder, "requested_device", None) != dev:
                try:
                    self._embedder = VoiceEmbedder(requested_device=dev)
                except Exception as e:
                    print(f"  [SPK] Notice: could not switch VoiceEmbedder device: {e}")

    def _on_audio_frame(self, frame: AudioFrame) -> None:
        try:
            with self._lock:
                ts = frame.timestamp
                if ts in self._pending_metadata:
                    metadata = self._pending_metadata.pop(ts)
                    self._process_synced(frame, metadata)
                else:
                    self._pending_frames[ts] = frame
                    # Prevent memory leak: drop oldest unmatched frames
                    if len(self._pending_frames) > 500:
                        oldest = sorted(self._pending_frames.keys())[:250]
                        for k in oldest:
                            del self._pending_frames[k]
        except Exception as e:
            import traceback
            print(f"Error in SpeakerEngine _on_audio_frame: {e}", file=sys.stderr)
            traceback.print_exc()
            
    def _on_metadata(self, metadata: dict) -> None:
        try:
            with self._lock:
                ts = metadata["timestamp"]
                if ts in self._pending_frames:
                    frame = self._pending_frames.pop(ts)
                    self._process_synced(frame, metadata)
                else:
                    self._pending_metadata[ts] = metadata
                    # Prevent memory leak: drop oldest unmatched metadata
                    if len(self._pending_metadata) > 500:
                        oldest = sorted(self._pending_metadata.keys())[:250]
                        for k in oldest:
                            del self._pending_metadata[k]
        except Exception as e:
            import traceback
            print(f"Error in SpeakerEngine _on_metadata: {e}", file=sys.stderr)
            traceback.print_exc()
            
    def _process_synced(self, frame: AudioFrame, metadata: dict) -> None:
        if getattr(self, "_force_split", False):
            print("  [SPK] Mid-utterance speaker change chunk flush!")
            self._emit_segment(is_final=True)
            self._silence_frames = 0
            self._force_split = False
            
        if metadata.get("speech", False):
            self._silence_frames = 0
            if not self._current_segment:
                self._segment_start_time = frame.timestamp
                import uuid
                self._current_utterance_id = str(uuid.uuid4())
                self._current_speaker_id = None
                self._current_speaker_name = None
                self._last_id_frame = 0
                
            self._current_segment.append(frame)
            self._speech_frames.append(frame)  # Track clean speech separately
            
            # Every 10 frames (200ms), emit a live update (partial)
            if len(self._current_segment) % 10 == 0:
                self._emit_segment(is_final=False)
            
            # Force a hard flush if they speak non-stop for 2 seconds (100 frames)
            # This prevents two fast-talking people from being lumped into the same transcription chunk!
            if len(self._current_segment) >= 100:
                print("  [SPK] Forced 2-second limit chunk flush")
                self._emit_segment(is_final=True)
                self._silence_frames = 0
        else:
            # Silence detected -> smooth it out! 
            # Flush if we hit 0.3 seconds (15 frames) of pure silence. 
            # 0.6s was still too long for extremely fast back-to-back talking.
            if self._current_segment:
                self._silence_frames = getattr(self, "_silence_frames", 0) + 1
                if self._silence_frames >= 15:
                    print("  [SPK] Silence chunk flush (0.3s pause)")
                    self._emit_segment(is_final=True)
                    self._silence_frames = 0
                else:
                    self._current_segment.append(frame)
                    if len(self._current_segment) % 10 == 0:
                        self._emit_segment(is_final=False)
                
    def _emit_segment(self, is_final: bool) -> None:
        """
        Extracts speaker ID from the current buffer and emits an event.
        If is_final=False, emits 'SpeakerActive' (partial).
        If is_final=True, emits 'SpeakerDetected' (final) and clears the buffer.
        """
        if not self._current_segment:
            return
            
        # Combine frames into a single buffer
        all_bytes = b"".join(f.pcm_bytes for f in self._current_segment)
        sr = self._current_segment[0].sample_rate
        
        # Identify the speaker periodically to detect mid-utterance changes
        speech_count = len(self._speech_frames)
        frames_since_id = speech_count - getattr(self, "_last_id_frame", 0)
        
        # If this is the final chunk and we STILL don't have an ID (e.g. short audio < 50 frames),
        # we MUST run synchronously. Otherwise, we'll publish the final chunk with a fallback ID!
        needs_sync = self.enabled and is_final and self._current_speaker_id is None and speech_count >= 20
        needs_async = self.enabled and not getattr(self, "_is_identifying", False) and (
            (self._current_speaker_id is None and speech_count >= 50) or 
            (self._current_speaker_id is not None and frames_since_id >= 40)
        )
        
        if needs_sync or needs_async:
            self._is_identifying = True
            self._last_id_frame = speech_count
            
            # Snapshot the last 50 speech-only frames (1 second) for the worker thread
            speech_snapshot = list(self._speech_frames[-50:])
            target_uid = getattr(self, "_current_utterance_id", None)
            
            def identify_worker():
                try:
                    if not speech_snapshot:
                        return
                    recent_bytes = b"".join(f.pcm_bytes for f in speech_snapshot)
                    recent_pcm = np.frombuffer(recent_bytes, dtype=np.int16)
                    emb = self._embedder.get_embedding(recent_pcm, sr)
                    spk_id, spk_name = self._registry.identify(emb)
                    
                    # Prevent a background thread from polluting the NEXT utterance!
                    if getattr(self, "_is_identifying", False) and getattr(self, "_current_utterance_id", None) == target_uid:
                        if self._current_speaker_id is None:
                            self._current_speaker_id = spk_id
                            self._current_speaker_name = spk_name
                        elif self._current_speaker_id != spk_id:
                            # Speaker changed mid-utterance! Force a split.
                            print(f"  [SPK] Speaker change detected mid-utterance! ({self._current_speaker_id} -> {spk_id})")
                            self._force_split = True
                finally:
                    # Only release the flag if we're still in the same utterance
                    if getattr(self, "_current_utterance_id", None) == target_uid:
                        self._is_identifying = False
                        
            if needs_sync:
                identify_worker()
            else:
                import threading
                threading.Thread(target=identify_worker, daemon=True).start()

        if not self.enabled:
            spk_id = "unknown"
            spk_name = "Unknown Speaker"
        elif self._current_speaker_id is None:
            # Not enough audio yet, or identification is still running in the background. Use fallback.
            fallback_id, fallback_name = self._registry.get_last_speaker()
            spk_id = fallback_id
            spk_name = fallback_name
        else:
            spk_id = self._current_speaker_id
            spk_name = self._current_speaker_name
            
        payload = {
            "utterance_id": getattr(self, "_current_utterance_id", "unknown"),
            "speaker_id": spk_id,
            "speaker_name": spk_name,
            "pcm_bytes": all_bytes,
            "sample_rate": sr,
            "start_time": self._segment_start_time
        }
        
        if is_final:
            self._bus.publish("SpeakerDetected", payload)
            self._current_segment = []
            self._speech_frames = []
            self._current_utterance_id = None
            self._current_speaker_id = None
            self._current_speaker_name = None
            self._is_identifying = False
        else:
            self._bus.publish("SpeakerActive", payload)
