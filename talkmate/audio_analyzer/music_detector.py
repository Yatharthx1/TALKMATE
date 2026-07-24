from talkmate.input_manager.input_manager import AudioFrame

class MusicDetector:
    """Analyzes frames to detect presence of music."""
    def process(self, frame: AudioFrame) -> bool:
        # Full music detection (e.g. using spectral flatness or a trained classifier like YAMNet)
        # requires significant FFT processing or a dedicated neural network.
        # For V1, we return False to maintain the pipeline interface without False Positives.
        return False
