from talkmate.input_manager.input_manager import AudioFrame

class OverlapDetector:
    """Analyzes frames to detect multiple overlapping speakers."""
    def process(self, frame: AudioFrame) -> bool:
        # Overlapping speech detection is typically solved using cross-correlation 
        # or a specialized CSS (Continuous Speech Separation) neural network.
        # For V1, we return False to maintain the pipeline interface without False Positives.
        return False
