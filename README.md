<div align="center">
  <img src="https://img.shields.io/badge/Status-Active-success.svg" alt="Status" />
  <img src="https://img.shields.io/badge/Python-3.10+-blue.svg" alt="Python Version" />
  <img src="https://img.shields.io/badge/AI-Whisper-orange.svg" alt="AI Engine" />
  <img src="https://img.shields.io/badge/VibeEngine-v8.0_Refined-purple.svg" alt="Vibe Engine" />
  <h1>🎙️ TalkMate Live Subtitles & Vibe Engine</h1>
  <p><em>Real-Time AI Audio Transcription, Speaker Diarization, and Deep Emotional Vibe Detection System</em></p>
</div>

---

## 📖 Overview
**TalkMate** is a high-performance, real-time AI audio transcription and emotional vibe detection application built for Windows. It intercepts system audio via WASAPI loopback, transcribes speech through OpenAI's Whisper model running locally on GPU/CPU, and dynamically projects color-coded live subtitles onto a desktop overlay or web dashboard.

TalkMate features a **Pure Feeling Vibe Engine** powered by local vector embedding similarity search (`all-MiniLM-L6-v2`) with a **20-turn sliding narrative memory window**. It presents the underlying emotional feeling, mood, and tone of spoken dialogue in real-time using crisp WhatsApp/Instagram-style HD Twemoji vector icons.

---

## ✨ Key Features

- 🎙️ **Real-Time Speech-to-Text**: High-speed, local Whisper transcription with live partial updates and instant auto-corrections.
- 🗣️ **Smart Speaker Diarization**: Isolates and color-codes distinct speakers in real-time.
- 🧠 **Pure Feeling Vibe Engine v8.0**: Evaluates the true emotional feeling, mood, and tone of dialogue instead of literal object nouns.
  - Features dedicated emotional anchors for cold flexes (`😏`), royal roasts (`🤌`), disrespect (`🖕`), clowning (`🤡`), lethal menaces (`☠️`), hype (`🔥`), and snake betrayals (`🐍`).
- ⌛ **20-Turn Deep Narrative Context Window**: Maintains a 20-turn sliding vector memory window ($\text{decay\_factor} = 0.80$) to understand conversation trajectories without performance overhead (<8ms latency).
- ✨ **Twemoji HD Vector SVG Rendering**: Subtitle overlays display crisp, modern vector emojis styled inline to match text font sizes.
- 🛡️ **Anti-Clutter & Smart Suppression**: Automatic suppression of neutral filler sentences, repeating emojis, and incomplete trailing fragments.
- 📺 **Multi-Client Viewports**:
  - **Desktop Transparent Overlay**: Frameless, click-through overlay floating over any video player or app.
  - **Web Dashboard & Live Transcript**: Auto-opening browser dashboard (`http://localhost:8000/dashboard`) with real-time controls.
- 📄 **Clean Transcript Exporter**: One-click timestamped `.txt` transcript exporting.

---

## 🧠 System Architecture

TalkMate uses a thread-safe, decoupled **EventBus** architecture allowing heavy AI workloads to execute asynchronously without blocking audio streaming or UI rendering:

- `AudioAnalyzer` ➔ Voice Activity Detection (VAD) & audio RMS metering.
- `SpeakerEngine` ➔ Audio feature extraction & speaker clustering.
- `TranscriptionEngine` ➔ Real-time Whisper audio-to-text inference.
- `TimelineEngine` ➔ Chronological utterance alignment & speaker grouping.
- `VibeEngine` ➔ Multimodal vector feeling search with 20-turn narrative memory.
- `InputManager` ➔ WASAPI loopback system audio recorder.

---

## 💻 Quick Start

### 1. Installation
Run the automated installer script:
```cmd
install.bat
```

### 2. Launching TalkMate
Run the single-click launcher:
```cmd
run.bat
```
*`run.bat` automatically starts the AI pipeline server and launches your browser to the Web Dashboard at `http://localhost:8000/dashboard`.*

---

## 🚀 Tech Stack
- **Backend**: Python 3.10+, FastAPI, Uvicorn, WebSockets
- **AI & NLP**: PyTorch, Sentence-Transformers (`all-MiniLM-L6-v2`), OpenAI Whisper
- **Audio Processing**: PyAudio, pyaudiowpatch, NumPy (WASAPI Loopback)
- **Frontend & UI**: Vanilla JavaScript, Twemoji SVG API, CSS Glassmorphism, PyQt6 (Desktop Overlay)

---

> *TalkMate represents an end-to-end, multi-threaded AI application bridging low-level WASAPI hardware audio streams with vector embedding NLP engines and desktop UI overlays.*
