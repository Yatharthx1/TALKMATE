import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from talkmate.event_bus import EventBus
from .multimodal_vibe import MultimodalVibeAnalyzer
from talkmate.audio_analyzer.acoustic_analyzer import AcousticAnalyzer

class VibeEngine:
    """
    Subscribes to: TranscriptionCompleted (both partial and final statuses)
    Publishes: VibeDetected
    
    Supports rapid live partial emoji fetching with non-blocking async execution and
    deep 20-turn conversation context memory.
    """
    def __init__(self, event_bus: EventBus):
        self._bus = event_bus
        self._executor = ThreadPoolExecutor(max_workers=2)
        self._analyzer = MultimodalVibeAnalyzer()
        self.enabled = True
        self._pending_partials = {} # utterance_id -> latest payload
        self._lock = threading.Lock()
        
        self._bus.subscribe("TranscriptionCompleted", self._on_transcription)
        self._bus.subscribe("SettingsChanged", self.apply_settings)

    def apply_settings(self, settings: dict) -> None:
        if "vibe_detection" in settings:
            self.enabled = settings["vibe_detection"]
        
    def _on_transcription(self, payload: dict) -> None:
        if not self.enabled:
            return
            
        status = payload.get("status", "final")
        uid = payload.get("utterance_id", "unknown")

        if status == "partial":
            # Rapid Live Partial Fetching: update latest pending partial for this utterance
            with self._lock:
                self._pending_partials[uid] = payload
            try:
                self._executor.submit(self._process_partial, uid)
            except RuntimeError:
                pass
        else:
            # Final Utterance: process immediately and push to permanent context memory
            with self._lock:
                self._pending_partials.pop(uid, None)
            try:
                self._executor.submit(self._process_final, payload)
            except RuntimeError:
                pass

    def _process_partial(self, uid: str) -> None:
        with self._lock:
            payload = self._pending_partials.pop(uid, None)
        if not payload:
            return
        self._execute_analysis(payload, is_final=False)

    def _process_final(self, payload: dict) -> None:
        self._execute_analysis(payload, is_final=True)

    def _execute_analysis(self, payload: dict, is_final: bool = True) -> None:
        try:
            text = payload.get("text", "")
            if not text.strip():
                return

            pcm_bytes = payload.get("pcm_bytes")
            sr = payload.get("sample_rate")
            
            # Extract acoustic metrics
            acoustics = AcousticAnalyzer.analyze_utterance(pcm_bytes, sr) if pcm_bytes else None
            
            # Evaluate pure feeling vibe
            emojis = self._analyzer.analyze_vibe(
                text=text, 
                acoustics=acoustics, 
                speaker_name=payload.get("speaker_name"),
                is_final=is_final
            )
            
            if not emojis:
                emojis = ""
                
            vibe_payload = {
                "utterance_id": payload.get("utterance_id"),
                "speaker_name": payload.get("speaker_name", "Unknown"),
                "text": text,
                "emojis": emojis,
                "start_time": payload.get("start_time", 0.0),
                "status": payload.get("status", "final"),
                "is_partial": not is_final
            }
            
            self._bus.publish("VibeDetected", vibe_payload)
            
        except Exception as e:
            import traceback
            import sys
            print(f"Error in VibeEngine thread: {e}", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
