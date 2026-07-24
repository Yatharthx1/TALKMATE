import sys
import queue
import threading

from talkmate.event_bus import EventBus
from talkmate.input_manager.input_manager import AudioFrame

from .vad import SileroVAD
from .audio_quality import AudioQualityAnalyzer
from .music_detector import MusicDetector
from .overlap_detector import OverlapDetector

class AudioAnalyzer:
    """
    Analyzes incoming audio frames and generates metadata.
    Subscribes to: AudioFrameReceived
    Publishes: AudioAnalysisCompleted

    Processes frames in a dedicated worker thread so it never blocks
    the InputManager's publish thread (VAD inference can take 5–15 ms).
    """
    def __init__(self, event_bus: EventBus):
        self._bus = event_bus
        self._vad = SileroVAD()
        self._quality = AudioQualityAnalyzer()
        self._music = MusicDetector()
        self._overlap = OverlapDetector()

        self._queue: queue.Queue[AudioFrame] = queue.Queue(maxsize=200)
        self._worker = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker.start()

        self._bus.subscribe("AudioFrameReceived", self._on_audio_frame)

    def _on_audio_frame(self, frame: AudioFrame) -> None:
        """Called from the publish-worker thread. Just enqueues — never blocks."""
        try:
            self._queue.put_nowait(frame)
        except queue.Full:
            # Drop the oldest frame to stay alive rather than stalling
            try:
                self._queue.get_nowait()
            except queue.Empty:
                pass
            self._queue.put_nowait(frame)

    def _worker_loop(self) -> None:
        """Dedicated thread that runs VAD + quality analysis sequentially."""
        while True:
            try:
                frame = self._queue.get()
                self._process(frame)
            except Exception as e:
                import traceback
                print(f"Error in AudioAnalyzer worker: {e}", file=sys.stderr)
                traceback.print_exc()

    def _process(self, frame: AudioFrame) -> None:
        # 1. Fast quality metrics (RMS, silence, clipping)
        quality = self._quality.analyze(frame)
        
        # 2. VAD (handles rebuffering to 30ms internally)
        speech = self._vad.process(frame)
        
        # 3. Music and Overlap detection
        music = self._music.process(frame)
        overlap = self._overlap.process(frame)
        
        # 4. Publish metadata
        metadata = {
            "speech": speech,
            "music": music,
            "overlap": overlap,
            "noise_level": quality["noise_level"],
            "silence": quality["silence"],
            "clipping": quality["clipping"],
            "timestamp": frame.timestamp
        }
        
        self._bus.publish("AudioAnalysisCompleted", metadata)
