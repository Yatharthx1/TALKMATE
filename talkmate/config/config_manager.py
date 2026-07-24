"""
ConfigManager — Persistent, hot-reloadable settings store for TALKMATE.

Settings are persisted to a JSON file on disk. When update() is called,
the new values are saved immediately AND a 'SettingsChanged' event is
published on the EventBus so every engine can react without a restart.
"""

import json
import os
import threading
from typing import Any


# Sensible defaults — matches what the dashboard UI ships with
_DEFAULTS = {
    "subtitles_enabled": True,
    "speaker_detection": True,
    "vibe_detection": True,
    "mic_enabled": False,
    "system_enabled": True,
    "audio_device": "default",
    "char_limit": 25,
    "font_size": 48,
    "primary_color": "#ffffff",
    "whisper_model": "medium.en",
    "compute_device": "cuda",
}

# Settings file lives next to the repo root (not inside talkmate/)
_SETTINGS_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "talkmate_settings.json",
)


class ConfigManager:
    """Thread-safe, file-backed settings manager with EventBus integration."""

    def __init__(self, bus=None):
        self._bus = bus
        self._lock = threading.Lock()
        self._settings: dict[str, Any] = dict(_DEFAULTS)
        self._load()

    # ── Public API ──────────────────────────────────────────────

    def get(self, key: str, default=None):
        """Return a single setting value."""
        with self._lock:
            return self._settings.get(key, default)

    def get_all(self) -> dict:
        """Return a snapshot of all settings."""
        with self._lock:
            return dict(self._settings)

    def update(self, partial: dict) -> dict:
        """
        Merge *partial* into the current settings, persist to disk,
        and broadcast a SettingsChanged event so engines can react.
        Returns the full settings dict after the merge.
        """
        with self._lock:
            self._settings.update(partial)
            snapshot = dict(self._settings)
            self._save_locked()

        # Publish OUTSIDE the lock to avoid deadlocks with engine callbacks
        if self._bus is not None:
            self._bus.publish("SettingsChanged", snapshot)

        return snapshot

    def set_bus(self, bus) -> None:
        """Late-bind the EventBus (useful when the bus is created after the config)."""
        self._bus = bus

    # ── Internal ────────────────────────────────────────────────

    def _load(self) -> None:
        """Load settings from disk, falling back to defaults for missing keys."""
        if not os.path.exists(_SETTINGS_PATH):
            return
        try:
            with open(_SETTINGS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                self._settings.update(data)
        except Exception as e:
            print(f"[ConfigManager] Warning: could not load {_SETTINGS_PATH}: {e}")

    def _save_locked(self) -> None:
        """Write current settings to disk. Caller must hold self._lock."""
        try:
            with open(_SETTINGS_PATH, "w", encoding="utf-8") as f:
                json.dump(self._settings, f, indent=2)
        except Exception as e:
            print(f"[ConfigManager] Warning: could not save {_SETTINGS_PATH}: {e}")
