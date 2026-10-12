<div align="center">
  <img src="https://img.shields.io/badge/Status-Active-success.svg" alt="Status" />
  <img src="https://img.shields.io/badge/Python-3.10+-blue.svg" alt="Python Version" />
  <img src="https://img.shields.io/badge/CUDA-Universal_NVIDIA_Support-green.svg" alt="CUDA Support" />
  <img src="https://img.shields.io/badge/AI-Whisper_Local-orange.svg" alt="AI Engine" />
  <img src="https://img.shields.io/badge/VibeEngine-v8.0_Refined-purple.svg" alt="Vibe Engine" />
  <h1>🎙️ TalkMate Live Subtitles & Vibe Engine</h1>
  <p><em>Universal Real-Time AI Audio Transcription, Speaker Diarization, and Deep Emotional Vibe Detection System</em></p>
</div>

---

## 📖 Overview
**TalkMate** is a high-performance, real-time AI audio transcription and emotional vibe detection application engineered for universal compatibility across **every NVIDIA GPU generation** (GTX 10-series through RTX 50-series) as well as CPU-only devices. It captures system audio via WASAPI loopback (or microphones), transcribes speech with Whisper models running locally on GPU/CPU, and dynamically projects color-coded live subtitles onto a transparent desktop overlay or web dashboard.

TalkMate features a **Pure Feeling Vibe Engine** powered by local vector embedding similarity search (`all-MiniLM-L6-v2`) with a **20-turn sliding narrative memory window**. It projects the underlying emotional feeling, mood, and tone of spoken dialogue in real-time using crisp WhatsApp/Instagram-style HD Twemoji vector icons.

---

## ⚡ Universal Hardware & NVIDIA GPU Compatibility

TalkMate includes an automated **Hardware & Acceleration Compatibility Layer** (`talkmate/hardware.py`) ensuring plug-and-play execution on any machine:

- 🎮 **All NVIDIA Architectures Supported**:
  - **Blackwell (RTX 50-series: 5060, 5060 Ti, 5070, 5080, 5090, B-series)**: Native CUDA CTranslate2 acceleration with runtime kernel safety probing.
  - **Ada Lovelace (RTX 40-series: 4060, 4070, 4080, 4090, L-series)**: Full Tensor Core FP16 and INT8 acceleration.
  - **Ampere (RTX 30-series: 3050, 3060, 3070, 3080, 3090, A-series)**: Optimized FP16 & INT8 inference.
  - **Turing & Volta (RTX 20-series, GTX 16-series, Titan V, T4)**: Tensor Core accelerated.
  - **Pascal & Maxwell (GTX 10-series, GTX 900-series)**: Auto-switched to `int8_float16` or FP32 for maximum throughput.
- 🧠 **Dynamic VRAM Scaling (2GB to 24GB+)**:
  - Automatically profiles GPU VRAM:
    - **8GB+ VRAM**: High-precision `float16` (Medium / Large-v3 models).
    - **4GB–6GB VRAM**: Low-memory `int8_float16` mode (halves VRAM consumption while preserving accuracy).
    - **<4GB VRAM / Entry GPUs**: Quantized `int8_float16` or `int8` with Base/Small models.
- 🛡️ **Multi-Tier Progressive Fallback**:
  - If CUDA VRAM is exhausted or drivers fail, the pipeline automatically steps down (`CUDA float16` ➔ `CUDA int8_float16` ➔ `CUDA int8` ➔ `CPU int8`) instead of crashing.
- ⚙️ **Automatic Windows CUDA DLL Resolution**:
  - Automatically discovers and registers `cublas64_12.dll`, `cudnn64_9.dll`, and CUDA runtime libraries across site-packages and system directories, eliminating missing DLL crashes.
- 💻 **Runs on ANY Device**:
  - Systems without dedicated NVIDIA graphics automatically run in multi-threaded CPU mode (`int8` quantized).

---

## ✨ Key Features

- 🎙️ **Real-Time Speech-to-Text**: High-speed, local Whisper transcription with live partial updates and instant auto-corrections.
- 🗣️ **Smart Speaker Diarization**: Isolates and color-codes distinct speakers in real-time using ECAPA-TDNN.
- 🧠 **Pure Feeling Vibe Engine v8.0**: Evaluates the true emotional feeling, mood, and tone of dialogue instead of literal object nouns.
  - Features dedicated emotional anchors for cold flexes (`😏`), royal roasts (`🤌`), disrespect (`🖕`), clowning (`🤡`), lethal menaces (`☠️`), hype (`🔥`), and snake betrayals (`🐍`).
- ✨ **Twemoji HD Vector SVG Rendering**: Subtitle overlays display crisp, modern vector emojis styled inline to match text font sizes.
- 🛡️ **Anti-Clutter & Smart Suppression**: Automatic suppression of neutral filler sentences, repeating emojis, and incomplete trailing fragments.
- 📺 **Multi-Client Viewports**:
  - **Desktop Transparent Overlay**: Frameless, click-through overlay floating over any video player, game, or meeting app.
  - **Web Dashboard & Live Transcript**: Auto-opening browser dashboard (`http://localhost:8000/dashboard`) with real-time controls.
- 📄 **Clean Transcript Exporter**: One-click timestamped `.txt` transcript exporting.

---

## 💻 Quick Start & Easy Setup

### 1. One-Click Automated Installation

**Windows**:
```cmd
install.bat
```
*The installer automatically detects whether you have an NVIDIA GPU, installs the optimal PyTorch CUDA or CPU wheel, installs all dependencies, and runs a diagnostic self-check.*

**Linux / macOS**:
```bash
chmod +x install.sh run.sh
./install.sh
```

### 2. Verify Your Setup (Optional Diagnostics)
Verify your GPU acceleration and audio setup anytime with the built-in diagnostic tool:
```bash
python setup_check.py
```

### 3. Launching TalkMate
Double-click `run.bat` (or run `./run.sh` on Linux/macOS):
```cmd
run.bat
```
*`run.bat` starts the AI pipeline server, prints your hardware profile, and launches your browser to the Web Dashboard at `http://localhost:8000/dashboard`.*

---

## 🧠 System Architecture

TalkMate uses a thread-safe, decoupled **EventBus** architecture allowing heavy AI workloads to execute asynchronously without blocking audio streaming or UI rendering:

- `Hardware Layer` ➔ Detects GPU capabilities, registers CUDA DLLs, manages memory fallbacks.
- `AudioAnalyzer` ➔ Voice Activity Detection (VAD) & audio RMS metering.
- `SpeakerEngine` ➔ Audio feature extraction & speaker clustering (ECAPA-TDNN).
- `TranscriptionEngine` ➔ Real-time Whisper audio-to-text inference with multi-tier fallback.
- `TimelineEngine` ➔ Chronological utterance alignment & speaker grouping.
- `VibeEngine` ➔ Multimodal vector feeling search with 20-turn narrative memory.
- `InputManager` ➔ WASAPI loopback system audio recorder with automatic mic fallback.

---

## 🚀 Tech Stack
- **Backend**: Python 3.10+, FastAPI, Uvicorn, WebSockets
- **AI & NLP**: PyTorch, faster-whisper (CTranslate2), SpeechBrain ECAPA-TDNN, Sentence-Transformers
- **Hardware Acceleration**: NVIDIA CUDA, cuBLAS, cuDNN, dynamic INT8/FP16 quantization
- **Audio Processing**: PyAudio, pyaudiowpatch, NumPy (WASAPI Loopback)
- **Frontend & UI**: Vanilla JavaScript, Twemoji SVG API, CSS Glassmorphism, PyQt5 (Desktop Overlay)

---

> *TalkMate delivers seamless, real-time audio transcription and emotional intelligence across all hardware profiles, from entry-level laptops to high-end NVIDIA RTX workstations.*
