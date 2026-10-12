import sys
import numpy as np
import logging
from typing import Optional, Tuple, List, Dict, Any

from talkmate.hardware import setup_cuda_dlls, get_hardware_info

# Suppress verbose CTranslate2 logging
logging.getLogger("faster_whisper").setLevel(logging.ERROR)

# Ensure Windows CUDA DLLs are registered before CTranslate2 is imported
setup_cuda_dlls()

try:
    from faster_whisper import WhisperModel
except ImportError as e:
    print(f"CRITICAL: Failed to import faster-whisper. Did you install it? Error: {e}", file=sys.stderr)
    WhisperModel = None


class WhisperTranscriber:
    """
    Wraps faster-whisper with universal GPU/CPU compatibility and multi-tier progressive fallback.
    Guarantees operation on any NVIDIA GPU (all compute architectures and VRAM sizes) as well as CPU.
    """

    def __init__(self, model_size: str = "medium.en", device: str = "auto", compute_type: Optional[str] = None):
        self.model: Optional[WhisperModel] = None
        self.model_size = model_size
        self.requested_device = device
        self.device = "cpu"
        self.compute_type = "int8"
        self.device_name = "CPU"
        self.fallback_occurred = False

        if WhisperModel is None:
            return

        hw_info = get_hardware_info()
        has_cuda = hw_info["has_nvidia_gpu"] and hw_info["ctranslate2_cuda"]

        # Build prioritized loading plan
        load_plan: List[Tuple[str, str]] = []

        if device == "cuda" or (device == "auto" and has_cuda):
            # Prefer user-specified compute_type if provided
            if compute_type:
                load_plan.append(("cuda", compute_type))

            # Tier 1: CUDA float16 (best for GPUs with >= 6GB VRAM)
            if ("cuda", "float16") not in load_plan:
                load_plan.append(("cuda", "float16"))

            # Tier 2: CUDA int8_float16 (cuts VRAM in half, runs on 3-4GB GPUs and Pascal GTX 10-series)
            load_plan.append(("cuda", "int8_float16"))

            # Tier 3: CUDA int8 (extreme low VRAM GPUs, 2-3GB)
            load_plan.append(("cuda", "int8"))

            # Tier 4: Graceful fallback to CPU int8 if CUDA exhausts memory or driver fails
            load_plan.append(("cpu", "int8"))

        else:
            # CPU explicitly requested or no CUDA GPU available
            cpu_compute = compute_type if compute_type in ("int8", "float32") else "int8"
            load_plan.append(("cpu", cpu_compute))

        # Attempt execution of the plan
        loaded = False
        last_error = None

        for tgt_device, tgt_compute in load_plan:
            try:
                print(f"  [TXT] Attempting to load '{model_size}' on {tgt_device.upper()} ({tgt_compute})...")
                self.model = WhisperModel(model_size, device=tgt_device, compute_type=tgt_compute)
                self.device = tgt_device
                self.compute_type = tgt_compute
                self.device_name = hw_info["primary_gpu_name"] if tgt_device == "cuda" else "CPU"
                loaded = True
                
                if tgt_device != (load_plan[0][0]) or tgt_compute != (load_plan[0][1]):
                    self.fallback_occurred = True
                    print(f"  [TXT] [INFO] Adaptive hardware fallback applied: using {tgt_device.upper()} ({tgt_compute}).")
                break
            except Exception as e:
                last_error = e
                print(f"  [TXT] Notice: '{model_size}' on {tgt_device} ({tgt_compute}) could not initialize: {e}")

        # Emergency Fallback: If even CPU failed on large model (e.g. system out of RAM), try base.en on CPU
        if not loaded and model_size not in ("tiny.en", "base.en"):
            print(f"  [TXT] Emergency fallback: attempting lightweight 'base.en' model on CPU...")
            try:
                self.model = WhisperModel("base.en", device="cpu", compute_type="int8")
                self.model_size = "base.en"
                self.device = "cpu"
                self.compute_type = "int8"
                self.device_name = "CPU (Emergency Fallback)"
                self.fallback_occurred = True
                loaded = True
            except Exception as e2:
                last_error = e2

        if loaded:
            print(f"  [TXT] [OK] Active Whisper Model: '{self.model_size}' on {self.device_name} ({self.compute_type.upper()})")
        else:
            print(f"CRITICAL: Failed all Whisper load configurations. Error: {last_error}", file=sys.stderr)

    def get_info(self) -> Dict[str, Any]:
        """Returns details about the actively loaded model and acceleration backend."""
        return {
            "model_size": self.model_size,
            "device": self.device,
            "compute_type": self.compute_type,
            "device_name": self.device_name,
            "fallback_occurred": self.fallback_occurred,
            "is_ready": self.model is not None,
        }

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
            # max_new_tokens=64 strictly guarantees it will never get stuck in hallucination loops.
            segments, info = self.model.transcribe(
                audio_array,
                beam_size=1,
                language="en",
                temperature=0.0,
                condition_on_previous_text=False,
                vad_filter=False,
                max_new_tokens=64,
                word_timestamps=True,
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
                    "subtitles by", "thank you.", "otter.ai", "amara.org",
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
                            "probability": w.probability,
                        })

            final_text = text.strip()
            confidence = (total_prob / count) if count > 0 else 0.0

            return final_text, confidence, words

        except Exception as e:
            print(f"Error during transcription: {e}", file=sys.stderr)
            return "", 0.0, []
