import numpy as np
import sys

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
    """Wraps SpeechBrain ECAPA-TDNN to extract d-vector embeddings from audio."""
    def __init__(self, target_sr: int = 16000):
        self.target_sr = target_sr
        # PyTorch pre-compiled binaries do not yet have the CUDA kernels for the RTX 50-series.
        # We must force PyTorch to use CPU to prevent "no kernel image" crashes.
        self.device = "cpu"
        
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
                
            # Loads the pretrained ECAPA-TDNN from HuggingFace
            # If this fails, we WANT it to crash loudly so we can see the exact error
            self.classifier = EncoderClassifier.from_hparams(
                source="speechbrain/spkrec-ecapa-voxceleb", 
                run_opts={"device": self.device}, 
                savedir="tmp_model"
            )

    def get_embedding(self, pcm_data: np.ndarray, sr: int) -> np.ndarray:
        """Extracts a 192-dimensional d-vector from a chunk of audio."""
        if self.classifier is None or len(pcm_data) == 0:
            return np.zeros(192, dtype=np.float32)
            
        # Convert raw int16 to float32 tensor
        # Ensure it's correctly normalized
        signal = torch.from_numpy(pcm_data.astype(np.float32) / 32768.0).unsqueeze(0).to(self.device)
        
        # Resample to 16kHz if needed
        if sr != self.target_sr:
            signal = torchaudio.functional.resample(signal, sr, self.target_sr)
            
        # Ensure minimum length to prevent convolution/padding crashes in SpeechBrain.
        # CRITICAL: We tile (repeat) the signal instead of zero-padding!
        # Zero-padding injects silence that ECAPA-TDNN treats as a distinct voice,
        # producing garbage embeddings that don't match any real speaker.
        min_len = self.target_sr  # 1 second at 16kHz
        if signal.shape[1] < min_len:
            repeats = (min_len // signal.shape[1]) + 1
            signal = signal.repeat(1, repeats)[:, :min_len]

            
        with torch.no_grad():
            embeddings = self.classifier.encode_batch(signal)
            
        return embeddings.squeeze().numpy()
