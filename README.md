<div align="center">
  <img src="https://img.shields.io/badge/Status-Active-success.svg" alt="Status" />
  <img src="https://img.shields.io/badge/Python-3.10+-blue.svg" alt="Python Version" />
  <img src="https://img.shields.io/badge/AI-Whisper-orange.svg" alt="AI Engine" />
  <h1>🎙️ TalkMate Live Subtitles</h1>
  <p><em>Real-Time AI Audio Transcription, Speaker Diarization, and Sentiment Analysis System</em></p>
</div>

---

## 📖 Overview
TalkMate is a high-performance, real-time AI transcription application designed to provide system-wide live subtitles on Windows. It captures system audio via WASAPI loopback, processes it through OpenAI's Whisper model (running locally on GPU), and dynamically renders color-coded subtitles with speaker diarization.

Built as a multi-threaded, event-driven architecture, TalkMate ensures zero-blocking audio pipelines, enabling lightning-fast UI updates whether viewing the subtitles via the **Web Dashboard** or the **Transparent Qt Desktop Overlay**.

## ✨ Key Features
- **Real-Time Whisper Transcription:** Utilizes `medium.en` on CUDA for highly accurate, localized, and private speech-to-text.
- **Smart Speaker Diarization:** Intelligently tracks and color-codes different speakers in real-time, gracefully handling dialogue pacing.
- **Vibe Engine (Sentiment Analysis):** Attaches context-aware emojis to the end of sentences based on the sentiment of the dialogue.
- **System-Wide Audio Capture:** Intercepts system audio output (WASAPI loopback) with zero-padding digital silence injection to prevent audio-driver stalls.
- **Multi-Client UIs:**
  - **FastAPI Web Dashboard:** Manage settings, model loading, and view the live scrolling transcript.
  - **PyQt6 Desktop Overlay:** A frameless, transparent, click-through overlay that floats over any application or video player.
- **Exportable Logs:** Download fully formatted timestamped `.txt` transcripts of your sessions.

## 🧠 System Architecture
TalkMate is built around a central, thread-safe **EventBus**. This allows heavy AI workloads (like Whisper inference) to run asynchronously on background threads without ever blocking the audio stream or the UI.

- `AudioAnalyzer` -> Identifies voice activity (VAD)
- `SpeakerEngine` -> Isolates and tags distinct voice signatures
- `TranscriptionEngine` -> Converts PCM audio bytes into text
- `TimelineEngine` -> Merges consecutive utterances into a clean chronological flow
- `VibeEngine` -> Evaluates conversational sentiment
- `InputManager` -> WASAPI loopback interface for real-time audio streams

## 🚀 Tech Stack
- **Backend:** Python, FastAPI, uvicorn, WebSockets
- **Audio Processing:** PyAudio, pyaudiowpatch, NumPy
- **AI / ML:** OpenAI Whisper, PyTorch (CUDA)
- **Frontend / UI:** Vanilla JS, HTML/CSS, PyQt6 (Desktop Overlay)

## 🔮 Future Improvements
While the core transcription pipeline is solid, planned improvements include:
- **Overlapping Speech Handling:** Improving the diarization threshold to better parse scenarios where multiple speakers talk over each other aggressively (e.g., heated movie dialogue).
- **Dynamic Context Memory:** Giving the Vibe Engine more conversation history for even more accurate sentiment.

---

> *Created for my portfolio. TalkMate represents my ability to architect complex, multi-threaded AI pipelines bridging hardware audio APIs with modern frontend and desktop interfaces.*
