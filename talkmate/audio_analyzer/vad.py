import numpy as np

try:
    import torch
except ImportError:
    torch = None

from talkmate.input_manager.input_manager import AudioFrame

class SileroVAD:
    """Wraps Silero VAD for speech detection. Requires 16kHz, 512-sample frames."""
    
    def __init__(self, target_sr: int = 16000, window_samples: int = 512):
        self.target_sr = target_sr
        self.window_samples = window_samples
        
        self._buffer = np.empty(0, dtype=np.float32)
        self._latest_speech = False
        
        self.device = torch.device("cpu")
        self.model = None
        
        if torch is not None:
            try:
                self.model, utils = torch.hub.load(
                    repo_or_dir='snakers4/silero-vad',
                    model='silero_vad',
                    force_reload=False,
                    onnx=False
                )
                self.model = self.model.to(self.device)
            except Exception as e:
                print(f"Failed to load Silero VAD: {e}")

    def process(self, frame: AudioFrame) -> bool:
        """Processes a frame, rebuffering internally if needed, returns latest VAD state."""
        if self.model is None or torch is None:
            # Automatic offline fallback: compute RMS energy for speech detection
            pcm_arr = np.frombuffer(frame.pcm_bytes, dtype=np.int16)
            if len(pcm_arr) > 0:
                rms = np.sqrt(np.mean(pcm_arr.astype(np.float64)**2)) / 32768.0
                return bool(rms > 0.015)
            return False
            
        # 1. Convert to float32 [-1, 1]
        pcm = np.frombuffer(frame.pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        
        # 2. Resample to 16kHz if needed (linear interpolation)
        if frame.sample_rate != self.target_sr:
            if len(pcm) > 0:
                ratio = self.target_sr / frame.sample_rate
                target_len = int(len(pcm) * ratio)
                indices = np.linspace(0, len(pcm) - 1, target_len)
                pcm = np.interp(indices, np.arange(len(pcm)), pcm).astype(np.float32)
                
        self._buffer = np.concatenate([self._buffer, pcm])
        
        # 3. Process all complete windows in the buffer
        while len(self._buffer) >= self.window_samples:
            chunk = self._buffer[:self.window_samples]
            self._buffer = self._buffer[self.window_samples:]
            
            # Silero expects tensor of shape (batch, samples)
            tensor = torch.from_numpy(chunk).unsqueeze(0).to(self.device)
            with torch.no_grad():
                confidence = self.model(tensor, self.target_sr).item()
            
            self._latest_speech = confidence > 0.5
            
        return self._latest_speech
