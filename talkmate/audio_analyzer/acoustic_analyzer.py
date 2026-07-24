import numpy as np

class AcousticAnalyzer:
    """
    Analyzes an entire utterance's audio buffer to extract high-level 
    acoustic features (Volume, Tone/Expressiveness) for the Vibe Engine.
    """
    @staticmethod
    def analyze_utterance(pcm_bytes: bytes, sr: int) -> dict:
        if not pcm_bytes or sr == 0:
            return {
                "volume_level": "NORMAL",
                "tone_variance": "NORMAL",
                "rms": 0.0,
                "zcr": 0.0,
                "duration": 0.0
            }
            
        pcm = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        
        if len(pcm) == 0:
            return {
                "volume_level": "NORMAL",
                "tone_variance": "NORMAL",
                "rms": 0.0,
                "zcr": 0.0,
                "duration": 0.0
            }
            
        # 1. Volume (RMS Energy)
        rms = np.sqrt(np.mean(pcm**2))
        volume = "LOUD" if rms > 0.1 else ("QUIET" if rms < 0.02 else "NORMAL")
        
        # 2. Pitch/Tone Variation (Zero-Crossing Rate proxy)
        zcr = np.mean(np.abs(np.diff(np.sign(pcm))))
        tone = "EXPRESSIVE" if zcr > 0.15 else ("DEADPAN" if zcr < 0.05 else "NORMAL")
        
        duration = len(pcm) / sr
        
        return {
            "volume_level": volume,
            "tone_variance": tone,
            "rms": float(rms),
            "zcr": float(zcr),
            "duration": float(duration)
        }
