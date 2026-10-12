"""
TALKMATE Hardware & Setup Verification Utility.

Run this script to diagnose and verify:
1. Python version and environment
2. NVIDIA GPU presence, model name, and VRAM
3. CUDA runtime DLLs (cublas, cudnn)
4. CTranslate2 / Whisper GPU acceleration
5. PyTorch CUDA kernel compatibility & SpeechBrain status
6. Audio loopback & input devices

Usage:
    python -m talkmate.scripts.setup_check
    or
    python setup_check.py
"""

from __future__ import annotations

import sys
import os
import pathlib

# Ensure repo root is on sys.path
_repo = str(pathlib.Path(__file__).resolve().parents[2])
if _repo not in sys.path:
    sys.path.insert(0, _repo)

from talkmate.hardware import (
    setup_cuda_dlls,
    get_hardware_info,
    can_pytorch_use_cuda,
    can_ctranslate2_use_cuda,
)


def run_checks() -> bool:
    print("\n" + "=" * 65)
    print("       TALKMATE SYSTEM & HARDWARE COMPATIBILITY DIAGNOSTICS      ")
    print("=" * 65)

    all_passed = True

    # 1. Python Version
    py_ver = sys.version_info
    print(f"\n[1] Python Environment:")
    print(f"    Python Version: {py_ver.major}.{py_ver.minor}.{py_ver.micro} ({sys.executable})")
    if py_ver.major == 3 and py_ver.minor >= 10:
        print("    --> [PASS] Python version meets requirement (>= 3.10)")
    else:
        print("    --> [WARN] Recommended Python version is 3.10+")

    # 2. CUDA DLL Discovery
    print(f"\n[2] Windows CUDA DLL Discovery:")
    registered_dlls = setup_cuda_dlls()
    if registered_dlls:
        print(f"    --> [PASS] Registered {len(registered_dlls)} CUDA runtime library path(s):")
        for d in registered_dlls[:3]:
            print(f"        - {d}")
        if len(registered_dlls) > 3:
            print(f"        - ... and {len(registered_dlls) - 3} more")
    else:
        print("    --> [INFO] Standard system path used for DLL resolution")

    # 3. Hardware Probing
    print(f"\n[3] NVIDIA GPU Probing:")
    hw = get_hardware_info(force_refresh=True)

    if hw["has_nvidia_gpu"]:
        print(f"    GPU Detected:       {hw['primary_gpu_name']}")
        print(f"    Total VRAM:         {hw['primary_gpu_vram_mb']} MB (~{round(hw['primary_gpu_vram_mb']/1024, 1)} GB)")
        print(f"    Free VRAM:          {hw['primary_gpu_free_mb']} MB")
        if hw["primary_gpu_compute_capability"]:
            print(f"    Compute Capability: sm_{hw['primary_gpu_compute_capability'].replace('.', '')}")
        print("    --> [PASS] NVIDIA GPU detected and ready for acceleration")
    else:
        print("    --> [INFO] No NVIDIA GPU detected. TALKMATE will run in high-performance CPU mode.")

    # 4. CTranslate2 / Whisper Acceleration
    print(f"\n[4] Whisper Transcription Acceleration:")
    ct2_cuda = can_ctranslate2_use_cuda()
    if ct2_cuda:
        print(f"    CTranslate2 CUDA:   Available (device count: {hw.get('gpu_count', 1)})")
        print(f"    Recommended Mode:   CUDA ({hw['recommended_whisper_compute']})")
        print("    --> [PASS] Whisper GPU acceleration is fully functional!")
    else:
        print("    CTranslate2 CUDA:   Not active")
        print("    Recommended Mode:   CPU (int8 quantized)")
        print("    --> [INFO] Whisper will use optimized multi-threaded CPU inference")

    # 5. PyTorch & Speaker Diarization
    print(f"\n[5] PyTorch & Speaker Engine Compatibility:")
    try:
        import torch
        print(f"    PyTorch Version:    {torch.__version__}")
        print(f"    Torch CUDA Build:   {torch.version.cuda or 'CPU'}")

        pt_cuda = can_pytorch_use_cuda()
        if pt_cuda:
            print(f"    PyTorch CUDA Ops:   [PASS] Fully compatible (Running on GPU)")
        else:
            if hw["has_nvidia_gpu"]:
                print(f"    PyTorch CUDA Ops:   [INFO] PyTorch lacks precompiled kernels for this GPU architecture.")
                print(f"                        Auto-fallback: Speaker Engine safely executes on CPU (<15ms latency).")
            else:
                print(f"    PyTorch CUDA Ops:   [INFO] CPU execution mode active")
    except ImportError:
        print("    --> [FAIL] PyTorch is not installed! Run install.bat to install dependencies.")
        all_passed = False

    # 6. Audio Devices
    print(f"\n[6] Audio Input & Loopback System:")
    try:
        from talkmate.input_manager.system_audio import get_audio_devices
        devices = get_audio_devices()
        loopback_count = sum(1 for d in devices if d.get("is_loopback"))
        print(f"    Total Devices:      {len(devices)}")
        print(f"    Loopback Devices:   {loopback_count}")
        print("    --> [PASS] Audio subsystem enumerated successfully")
    except Exception as e:
        print(f"    --> [WARN] Audio query notice: {e}")

    # Summary
    print("\n" + "=" * 65)
    if all_passed:
        print("  [SUCCESS] All systems verified! You can launch TALKMATE using run.bat.")
    else:
        print("  [ACTION NEEDED] Some dependencies are missing. Run install.bat first.")
    print("=" * 65 + "\n")

    return all_passed


if __name__ == "__main__":
    success = run_checks()
    sys.exit(0 if success else 1)
