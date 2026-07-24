import sys
from concurrent.futures import ThreadPoolExecutor
from talkmate.event_bus import EventBus
from .tlm_analyzer import TLMAnalyzer

from talkmate.audio_analyzer.acoustic_analyzer import AcousticAnalyzer

class VibeEngine:
    """
    Subscribes to: TranscriptionCompleted (status: final)
    Publishes: VibeDetected
    """
    def __init__(self, event_bus: EventBus):
        self._bus = event_bus
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._analyzer = TLMAnalyzer()
        self.enabled = True
        
        self._bus.subscribe("TranscriptionCompleted", self._on_transcription)
        self._bus.subscribe("SettingsChanged", self.apply_settings)

    def apply_settings(self, settings: dict) -> None:
        if "vibe_detection" in settings:
            self.enabled = settings["vibe_detection"]
        
    def _on_transcription(self, payload: dict) -> None:
        if not self.enabled:
            return
        if payload.get("status") == "final":
            try:
                self._executor.submit(self._process, payload)
            except RuntimeError:
                pass
            
    def _process(self, payload: dict) -> None:
        try:
            text = payload["text"]
            pcm_bytes = payload.get("pcm_bytes")
            sr = payload.get("sample_rate")
            
            # Use the dedicated Audio Analyzer to extract acoustics!
            acoustics = AcousticAnalyzer.analyze_utterance(pcm_bytes, sr)
            
            # Print detailed acoustic logs (Safe from Emoji Unicode crashes)
            import sys
            print(f"\n[ACOUSTIC LOG] Text: '{text}'", file=sys.stderr)
            print(f"   -> RMS Energy:  {acoustics['rms']:.4f} ({acoustics['volume_level']})", file=sys.stderr)
            print(f"   -> Zero-Cross:  {acoustics['zcr']:.4f} ({acoustics['tone_variance']})", file=sys.stderr)
            print(f"   -> Duration:    {acoustics['duration']:.2f}s", file=sys.stderr)
            
            emojis = self._analyzer.analyze_vibe(text, acoustics)
            
            if not emojis:
                emojis = "😶"
                
            vibe_payload = {
                "utterance_id": payload.get("utterance_id"),
                "speaker_name": payload["speaker_name"],
                "text": text,
                "emojis": emojis,
                "start_time": payload["start_time"]
            }
            self._bus.publish("VibeDetected", vibe_payload)
            
        except Exception as e:
            import traceback
            import sys
            print(f"Error in VibeEngine thread: {e}", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
