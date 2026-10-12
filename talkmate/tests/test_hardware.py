"""
Unit tests for TALKMATE Hardware, CUDA Compatibility Layer, and Engine Fallbacks.
"""

from __future__ import annotations

import unittest
import numpy as np

from talkmate.hardware import (
    setup_cuda_dlls,
    get_hardware_info,
    can_pytorch_use_cuda,
    can_ctranslate2_use_cuda,
)
from talkmate.transcription_engine.whisper_transcriber import WhisperTranscriber
from talkmate.speaker_engine.embedding_model import VoiceEmbedder
from talkmate.audio_analyzer.vad import SileroVAD
from talkmate.input_manager.input_manager import AudioFrame


class TestHardwareCompatibility(unittest.TestCase):
    def test_setup_cuda_dlls(self):
        """Must run cleanly and return a list of registered paths."""
        res = setup_cuda_dlls()
        self.assertIsInstance(res, list)

    def test_get_hardware_info_structure(self):
        """Hardware dictionary must contain all required schema keys."""
        hw = get_hardware_info(force_refresh=True)
        self.assertIsInstance(hw, dict)
        self.assertIn("has_nvidia_gpu", hw)
        self.assertIn("primary_gpu_name", hw)
        self.assertIn("recommended_whisper_device", hw)
        self.assertIn("recommended_whisper_compute", hw)
        self.assertIn("recommended_speaker_device", hw)
        self.assertIn("ctranslate2_cuda", hw)
        self.assertIn("pytorch_cuda_available", hw)

    def test_can_pytorch_use_cuda_safe(self):
        """Must return a boolean without raising unhandled exceptions."""
        res = can_pytorch_use_cuda()
        self.assertIsInstance(res, bool)

    def test_can_ctranslate2_use_cuda_safe(self):
        """Must return a boolean without raising unhandled exceptions."""
        res = can_ctranslate2_use_cuda()
        self.assertIsInstance(res, bool)

    def test_whisper_transcriber_info(self):
        """WhisperTranscriber must load and provide valid info."""
        transcriber = WhisperTranscriber(model_size="tiny.en", device="auto")
        info = transcriber.get_info()
        self.assertIsInstance(info, dict)
        self.assertIn("device", info)
        self.assertIn("compute_type", info)
        self.assertIn("model_size", info)
        self.assertTrue(info["is_ready"])

    def test_vad_offline_rms_fallback(self):
        """SileroVAD must fall back to RMS energy detection when neural model is None."""
        vad = SileroVAD()
        vad.model = None  # simulate offline or missing model
        
        # 1. Silence frame (all zeros)
        silence_bytes = np.zeros(960, dtype=np.int16).tobytes()
        silence_frame = AudioFrame(pcm_bytes=silence_bytes, timestamp=0.0, sample_rate=48000)
        self.assertFalse(vad.process(silence_frame))

        # 2. High-energy speech frame (loud sine wave)
        t = np.linspace(0, 0.02, 960)
        signal = (np.sin(2 * np.pi * 440 * t) * 20000).astype(np.int16)
        speech_frame = AudioFrame(pcm_bytes=signal.tobytes(), timestamp=0.02, sample_rate=48000)
        self.assertTrue(vad.process(speech_frame))


if __name__ == "__main__":
    unittest.main()
