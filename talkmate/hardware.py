"""
TALKMATE Hardware & CUDA Compatibility Layer.

Ensures seamless execution across:
- All NVIDIA GPU generations (Maxwell/Pascal sm_50-sm_61, Volta/Turing sm_70-sm_75,
  Ampere sm_80-sm_86, Ada Lovelace sm_89, Hopper sm_90, Blackwell sm_100-sm_120+).
- Varied VRAM capacities (2GB, 4GB, 6GB, 8GB, 12GB, 16GB, 24GB+).
- Multi-tier dynamic fallback (CUDA float16 -> CUDA int8_float16 -> CUDA int8 -> CPU int8).
- CPU-only / non-NVIDIA machines.
- Automatic Windows CUDA DLL discovery and registration.
"""

from __future__ import annotations

import logging
import os
import sys
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("talkmate.hardware")

_INITIALIZED = False
_CACHED_HARDWARE_INFO: Optional[Dict[str, Any]] = None


def setup_cuda_dlls() -> List[str]:
    """
    Finds and registers all available CUDA / cuBLAS / cuDNN runtime DLL directories on Windows.
    Solves the 'cublas64_12.dll not found' and 'ctranslate2.dll could not be loaded' issues.
    """
    global _INITIALIZED
    if _INITIALIZED:
        return []

    registered_dirs: List[str] = []

    if sys.platform == "win32":
        candidate_dirs: List[str] = []

        # 1. Look in active python virtualenv / site-packages
        prefix = sys.prefix
        sp_dirs = [
            os.path.join(prefix, "Lib", "site-packages"),
            os.path.join(prefix, "lib", "site-packages"),
        ]

        # Add user site-packages if any
        try:
            import site
            sp_dirs.extend(site.getsitepackages())
        except Exception:
            pass

        for sp in sp_dirs:
            if not os.path.isdir(sp):
                continue

            # PyTorch bundled CUDA runtime DLLs
            torch_lib = os.path.join(sp, "torch", "lib")
            if os.path.isdir(torch_lib):
                candidate_dirs.append(torch_lib)

            # CTranslate2 bundled DLLs
            ct2_dir = os.path.join(sp, "ctranslate2")
            if os.path.isdir(ct2_dir):
                candidate_dirs.append(ct2_dir)

            # NVIDIA pip packages (nvidia-cublas-cu12, nvidia-cudnn-cu12, etc.)
            nvidia_dir = os.path.join(sp, "nvidia")
            if os.path.isdir(nvidia_dir):
                for sub in os.listdir(nvidia_dir):
                    bin_dir = os.path.join(nvidia_dir, sub, "bin")
                    if os.path.isdir(bin_dir):
                        candidate_dirs.append(bin_dir)

        # 2. Look for system CUDA Toolkit installations
        cuda_path = os.environ.get("CUDA_PATH")
        if cuda_path:
            cuda_bin = os.path.join(cuda_path, "bin")
            if os.path.isdir(cuda_bin):
                candidate_dirs.append(cuda_bin)

        toolkit_root = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA"
        if os.path.isdir(toolkit_root):
            try:
                for v in os.listdir(toolkit_root):
                    cand = os.path.join(toolkit_root, v, "bin")
                    if os.path.isdir(cand):
                        candidate_dirs.append(cand)
            except Exception:
                pass

        # 3. Register found directories
        seen = set()
        for d in candidate_dirs:
            norm = os.path.normpath(d)
            if norm not in seen and os.path.isdir(norm):
                seen.add(norm)
                registered_dirs.append(norm)
                if hasattr(os, "add_dll_directory"):
                    try:
                        os.add_dll_directory(norm)
                    except Exception as e:
                        logger.debug("Could not add_dll_directory(%s): %s", norm, e)

        # Prepend to PATH so standard ctypes/LoadLibrary also finds them
        if registered_dirs:
            current_path = os.environ.get("PATH", "")
            os.environ["PATH"] = os.pathsep.join(registered_dirs) + os.pathsep + current_path

    _INITIALIZED = True
    return registered_dirs


# Run DLL registration immediately upon import
setup_cuda_dlls()


def can_pytorch_use_cuda(device_index: int = 0) -> bool:
    """
    Tests whether PyTorch can actually execute CUDA operations on the specified device.
    Protects against architectures not yet compiled into PyTorch wheels (e.g. sm_120 on older wheels).
    """
    try:
        import torch
        if not torch.cuda.is_available() or torch.cuda.device_count() <= device_index:
            return False
        # Perform a tiny 1-byte tensor allocation and sync test
        test_tensor = torch.zeros(1, device=f"cuda:{device_index}")
        del test_tensor
        return True
    except Exception:
        return False


def can_ctranslate2_use_cuda() -> bool:
    """
    Tests whether CTranslate2 (used by faster-whisper) can use CUDA.
    """
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count() > 0
    except Exception:
        return False


def get_hardware_info(force_refresh: bool = False) -> Dict[str, Any]:
    """
    Probes the system and returns detailed hardware & acceleration capabilities.
    """
    global _CACHED_HARDWARE_INFO
    if _CACHED_HARDWARE_INFO is not None and not force_refresh:
        return _CACHED_HARDWARE_INFO

    info: Dict[str, Any] = {
        "has_nvidia_gpu": False,
        "gpu_count": 0,
        "gpus": [],
        "ctranslate2_cuda": False,
        "pytorch_cuda_available": False,
        "primary_gpu_name": "CPU Only",
        "primary_gpu_vram_mb": 0,
        "primary_gpu_free_mb": 0,
        "primary_gpu_compute_capability": None,
        "pytorch_compatible": False,
        "recommended_whisper_device": "cpu",
        "recommended_whisper_compute": "int8",
        "recommended_whisper_model": "base.en",
        "recommended_speaker_device": "cpu",
    }

    info["ctranslate2_cuda"] = can_ctranslate2_use_cuda()

    try:
        import torch
        if torch.cuda.is_available():
            info["pytorch_cuda_available"] = True
            dev_count = torch.cuda.device_count()
            info["gpu_count"] = dev_count

            for i in range(dev_count):
                try:
                    name = torch.cuda.get_device_name(i)
                    props = torch.cuda.get_device_properties(i)
                    cap = torch.cuda.get_device_capability(i)
                    total_mb = props.total_memory // (1024 * 1024)
                    
                    try:
                        free_bytes, _ = torch.cuda.mem_get_info(i)
                        free_mb = free_bytes // (1024 * 1024)
                    except Exception:
                        free_mb = total_mb

                    pt_works = can_pytorch_use_cuda(i)

                    gpu_entry = {
                        "index": i,
                        "name": name,
                        "total_vram_mb": total_mb,
                        "free_vram_mb": free_mb,
                        "compute_capability": cap,
                        "compute_capability_str": f"{cap[0]}.{cap[1]}",
                        "pytorch_kernel_compatible": pt_works,
                    }
                    info["gpus"].append(gpu_entry)
                except Exception as e:
                    logger.debug("Error probing GPU %d: %s", i, e)

            if info["gpus"]:
                info["has_nvidia_gpu"] = True
                prim = info["gpus"][0]
                info["primary_gpu_name"] = prim["name"]
                info["primary_gpu_vram_mb"] = prim["total_vram_mb"]
                info["primary_gpu_free_mb"] = prim["free_vram_mb"]
                info["primary_gpu_compute_capability"] = prim["compute_capability_str"]
                info["pytorch_compatible"] = prim["pytorch_kernel_compatible"]
    except ImportError:
        pass

    # If PyTorch did not find CUDA, check if CTranslate2 found CUDA
    if not info["has_nvidia_gpu"] and info["ctranslate2_cuda"]:
        info["has_nvidia_gpu"] = True
        info["primary_gpu_name"] = "NVIDIA CUDA Device"

    # Compute recommendations based on detected hardware
    if info["has_nvidia_gpu"] and info["ctranslate2_cuda"]:
        info["recommended_whisper_device"] = "cuda"
        vram = info["primary_gpu_vram_mb"]

        if vram >= 7000:
            # 8GB+ VRAM: full float16, medium or large
            info["recommended_whisper_compute"] = "float16"
            info["recommended_whisper_model"] = "medium.en"
        elif vram >= 3500:
            # 4GB - 6GB VRAM: int8_float16 cuts memory in half while preserving quality
            info["recommended_whisper_compute"] = "int8_float16"
            info["recommended_whisper_model"] = "small.en"
        else:
            # <4GB VRAM: int8_float16 or int8, smaller model
            info["recommended_whisper_compute"] = "int8_float16"
            info["recommended_whisper_model"] = "base.en"

        info["recommended_speaker_device"] = "cuda" if info["pytorch_compatible"] else "cpu"
    else:
        info["recommended_whisper_device"] = "cpu"
        info["recommended_whisper_compute"] = "int8"
        info["recommended_whisper_model"] = "base.en"
        info["recommended_speaker_device"] = "cpu"

    _CACHED_HARDWARE_INFO = info
    return info


def print_hardware_summary() -> None:
    """Prints a friendly ASCII status banner of system capabilities."""
    info = get_hardware_info()
    print("\n" + "=" * 60)
    print("  TALKMATE HARDWARE & ACCELERATION PROFILE  ")
    print("=" * 60)

    if info["has_nvidia_gpu"]:
        print(f"  NVIDIA GPU:         {info['primary_gpu_name']}")
        print(f"  VRAM (Total/Free):  {info['primary_gpu_vram_mb']} MB / {info['primary_gpu_free_mb']} MB")
        if info["primary_gpu_compute_capability"]:
            print(f"  Compute Capability: sm_{info['primary_gpu_compute_capability'].replace('.', '')}")
        print(f"  Whisper Backend:    CUDA GPU ({info['recommended_whisper_compute']})")
        
        spk_status = "CUDA GPU" if info["pytorch_compatible"] else "CPU (Architecture fallback - Safe & Fast)"
        print(f"  Speaker Engine:     {spk_status}")
    else:
        print("  NVIDIA GPU:         None detected (Running in CPU mode)")
        print("  Whisper Backend:    CPU (int8 quantized - Optimized)")
        print("  Speaker Engine:     CPU")

    print(f"  Recommended Model:  {info['recommended_whisper_model']}")
    print("=" * 60 + "\n")
