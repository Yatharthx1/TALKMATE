import numpy as np
from talkmate.input_manager.input_manager import AudioFrame

class AudioQualityAnalyzer:
    """Computes RMS energy, silence, and clipping for an audio frame."""
    def __init__(self, silence_threshold: float = 0.01):
        self.silence_threshold = silence_threshold

    def analyze(self, frame: AudioFrame) -> dict:
        pcm = np.frombuffer(frame.pcm_bytes, dtype=np.int16)
        
        # Check for max/min values indicating clipping
        clipping = bool(np.any((pcm >= 32767) | (pcm <= -32768)))
        
        if len(pcm) > 0:
            # Avoid overflow by casting to float64 before squaring
            rms = np.sqrt(np.mean(pcm.astype(np.float64)**2)) / 32768.0
        else:
            rms = 0.0
            
        silence = rms < self.silence_threshold
        noise_level = round(float(rms), 4)
        
        return {
            "clipping": clipping,
            "silence": silence,
            "noise_level": noise_level
        }
