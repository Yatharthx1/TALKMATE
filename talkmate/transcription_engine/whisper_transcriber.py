import sys
import numpy as np
import logging

# Suppress verbose CTranslate2 logging
logging.getLogger("faster_whisper").setLevel(logging.ERROR)

try:
    from faster_whisper import WhisperModel
except ImportError as e:
    print(f"CRITICAL: Failed to import faster-whisper. Did you install it? Error: {e}", file=sys.stderr)
    WhisperModel = None

class WhisperTranscriber:
    """Wraps faster-whisper for real-time model-agnostic transcription."""
    
    def __init__(self, model_size="medium.en", device="auto"):
        # medium.en provides massive accuracy improvements while easily fitting in an 8GB GPU
        self.model = None
        if WhisperModel is not None:
            def load_model(tgt_device, comp_type):
                return WhisperModel(model_size, device=tgt_device, compute_type=comp_type)
                
            if device == "auto":
                try:
                    self.device = "cuda"
                    compute_type = "float16"
                    self.model = load_model(self.device, compute_type)
                except Exception as e:
                    self.device = "cpu"
                    compute_type = "int8"
                    try:
                        self.model = load_model(self.device, compute_type)
                    except Exception as e2:
                        print(f"CRITICAL: Failed to load faster-whisper model '{model_size}' on CPU: {e2}", file=sys.stderr)
            else:
                try:
                    self.device = device
                    compute_type = "float16" if device == "cuda" else "int8"
                    self.model = load_model(self.device, compute_type)
                except Exception as e:
                    print(f"CRITICAL: Failed to load faster-whisper model '{model_size}' on {device}: {e}", file=sys.stderr)

    def transcribe(self, pcm_bytes: bytes, sample_rate: int) -> tuple[str, float, list]:
        """
        Takes raw 16-bit PCM audio and returns (text, average_confidence, words).
        words is a list of dicts: [{'word': str, 'start': float, 'end': float, 'probability': float}]
        """
        if self.model is None or not pcm_bytes:
            return "", 0.0, []
            
        audio_array = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        
        if sample_rate != 16000:
            ratio = 16000 / sample_rate
            target_len = int(len(audio_array) * ratio)
            indices = np.linspace(0, len(audio_array) - 1, target_len)
            audio_array = np.interp(indices, np.arange(len(audio_array)), audio_array).astype(np.float32)
            
        try:
            # beam_size=1 disables beam search (Greedy Decoding) making it 3-5x faster!
            # language="en" skips the language detection pass, doubling the speed for streaming chunks.
            # max_new_tokens=64 physically prevents Whisper from getting stuck in an infinite 
            # hallucination loop. A 2.0s audio chunk can realistically only hold ~10 words (15 tokens), 
            # so 64 is more than enough headroom, but strictly guarantees it will never take 12 seconds to generate!
            segments, info = self.model.transcribe(
                audio_array, 
                beam_size=1, 
                language="en", 
                temperature=0.0,
                condition_on_previous_text=False,
                vad_filter=False, 
                max_new_tokens=64,
                word_timestamps=True
            )
            
            text = ""
            total_prob = 0.0
            count = 0
            words = []
            
            for segment in segments:
                if segment.no_speech_prob > 0.6:
                    continue
                    
                txt_lower = segment.text.strip().lower()
                hallucinations = [
                    "thank you for watching", "thanks for watching", 
                    "thank you so much", "please subscribe", "subtitle by",
                    "subtitles by", "thank you.", "otter.ai", "amara.org"
                ]
                if any(h in txt_lower for h in hallucinations) and len(txt_lower.split()) <= 5:
                    continue
                    
                text += segment.text + " "
                total_prob += (1.0 - segment.no_speech_prob)
                count += 1
                
                # Extract word-level details
                if hasattr(segment, 'words') and segment.words:
                    for w in segment.words:
                        words.append({
                            "word": w.word.strip(),
                            "start": w.start,
                            "end": w.end,
                            "probability": w.probability
                        })
                
            final_text = text.strip()
            confidence = (total_prob / count) if count > 0 else 0.0
            
            return final_text, confidence, words
            
        except Exception as e:
            import sys
            print(f"Error during transcription: {e}", file=sys.stderr)
            return "", 0.0, []
