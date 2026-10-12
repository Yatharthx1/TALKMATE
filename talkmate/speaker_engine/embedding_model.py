import numpy as np
import sys
import logging
from typing import Optional

from talkmate.hardware import can_pytorch_use_cuda

logger = logging.getLogger("talkmate.speaker_engine")

try:
    import torch
    import torchaudio

    # Try new SpeechBrain API (>=1.0)
    try:
        from speechbrain.inference.speaker import EncoderClassifier
    except ImportError:
        # Fallback to old API (<=0.5)
        from speechbrain.pretrained import EncoderClassifier
except ImportError as e:
    print(f"CRITICAL: Failed to import SpeechBrain dependencies: {e}", file=sys.stderr)
    torch = None
    torchaudio = None
    EncoderClassifier = None


class VoiceEmbedder:
    """
    Wraps SpeechBrain ECAPA-TDNN to extract d-vector embeddings from audio.
    Dynamically uses CUDA GPU when supported by hardware & PyTorch, with automatic CPU fallback.
    """
    def __init__(self, target_sr: int = 16000, requested_device: Optional[str] = None):
        self.target_sr = target_sr
        self.classifier = None

        if requested_device == "cuda":
            self.device = "cuda" if can_pytorch_use_cuda() else "cpu"
        elif requested_device == "cpu":
            self.device = "cpu"
        else:
            # Auto: verify if PyTorch CUDA kernels actually execute without errors
            self.device = "cuda" if can_pytorch_use_cuda() else "cpu"

        if EncoderClassifier is not None:
            # Monkeypatch SpeechBrain to copy files instead of symlinking on Windows
            # This prevents the [WinError 1314] Symlink privilege error
            try:
                import speechbrain.utils.fetching as fetching
                import shutil

                def _force_copy(src, dst, strategy=None):
                    shutil.copy2(src, dst)
                fetching.link_with_strategy = _force_copy
            except Exception:
                pass

            # Attempt loading on chosen device, falling back to CPU if CUDA fails
            for dev in [self.device, "cpu"]:
                try:
                    self.classifier = EncoderClassifier.from_hparams(
                        source="speechbrain/spkrec-ecapa-voxceleb",
                        run_opts={"device": dev},
                        savedir="tmp_model",
                    )
                    self.device = dev
                    print(f"  [SPK] [OK] VoiceEmbedder initialized on {dev.upper()}")
                    break
                except Exception as e:
                    print(f"  [SPK] Warning: Could not initialize SpeechBrain on {dev}: {e}")
                    if dev == "cpu":
                        print("CRITICAL: Failed to load SpeechBrain ECAPA-TDNN on CPU", file=sys.stderr)

    def get_embedding(self, pcm_data: np.ndarray, sr: int) -> np.ndarray:
        """Extracts a 192-dimensional d-vector from a chunk of audio."""
        if self.classifier is None or len(pcm_data) == 0:
            return np.zeros(192, dtype=np.float32)

        try:
            # Convert raw int16 to float32 tensor
            signal = torch.from_numpy(pcm_data.astype(np.float32) / 32768.0).unsqueeze(0).to(self.device)

            # Resample to 16kHz if needed
            if sr != self.target_sr:
                signal = torchaudio.functional.resample(signal, sr, self.target_sr)

            # Ensure minimum length to prevent convolution/padding crashes in SpeechBrain.
            # CRITICAL: We tile (repeat) the signal instead of zero-padding!
            # Zero-padding injects silence that ECAPA-TDNN treats as a distinct voice.
            min_len = self.target_sr  # 1 second at 16kHz
            if signal.shape[1] < min_len:
                repeats = (min_len // signal.shape[1]) + 1
                signal = signal.repeat(1, repeats)[:, :min_len]

            with torch.no_grad():
                embeddings = self.classifier.encode_batch(signal)

            res = embeddings.squeeze().cpu().numpy()
            return res
        except Exception as e:
            logger.error("Error generating voice embedding: %s", e)
            return np.zeros(192, dtype=np.float32)
