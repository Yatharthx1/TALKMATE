from __future__ import annotations

import logging
import threading
from typing import Any

from talkmate.event_bus import EventBus

logger = logging.getLogger("talkmate.timeline_engine")


class TimelineEngine:
    """
    Subscribes to: TranscriptionCompleted
    Publishes: ConversationUpdated, ConversationCleared

    Maintains an append-only canonical timeline of the conversation (per agents.md),
    while computing a merged, readable display timeline for live UI and subtitle rendering.
    """

    def __init__(self, event_bus: EventBus, merge_gap_seconds: float = 2.0):
        self._bus = event_bus
        self.merge_gap_seconds = merge_gap_seconds
        self._lock = threading.Lock()

        # Canonical append-only history of utterances: utterance_id -> dict
        self._utterances: dict[str, dict[str, Any]] = {}
        # Chronological order of utterance IDs
        self._utterance_order: list[str] = []

        self._bus.subscribe("TranscriptionCompleted", self._on_transcription)
        self._bus.subscribe("ClearTimeline", self._on_clear)

    def _on_clear(self, payload: Any = None) -> None:
        self.clear()

    def clear(self) -> None:
        with self._lock:
            self._utterances.clear()
            self._utterance_order.clear()
        self._bus.publish("ConversationCleared", {})
        self._bus.publish("ConversationUpdated", {"timeline": [], "history": []})

    def get_history(self) -> list[dict[str, Any]]:
        """Return the complete, chronological, append-only conversation transcript."""
        with self._lock:
            return [self._strip_pcm(self._utterances[uid]) for uid in self._utterance_order]

    def get_display_timeline(self, window_seconds: float = 10.0) -> list[dict[str, Any]]:
        """Return merged recent dialogue chunks suitable for floating subtitles."""
        with self._lock:
            return self._build_display_timeline(window_seconds=window_seconds)

    @staticmethod
    def _strip_pcm(item: dict) -> dict:
        clean = item.copy()
        clean.pop("pcm_bytes", None)
        return clean

    def _on_transcription(self, payload: dict) -> None:
        with self._lock:
            try:
                uid = payload.get("utterance_id", "unknown")
                clean_payload = self._strip_pcm(payload)

                # Update existing utterance or register new
                if uid not in self._utterances:
                    self._utterance_order.append(uid)
                self._utterances[uid] = clean_payload

                # Build full chronological history
                full_history = [self._utterances[i] for i in self._utterance_order]

                # Build the floating subtitle display timeline (recent window + merged speaker blocks)
                display_timeline = self._build_display_timeline(window_seconds=6.0)

                self._bus.publish(
                    "ConversationUpdated",
                    {
                        "timeline": display_timeline,
                        "history": full_history,
                        "latest": clean_payload,
                    },
                )
            except Exception as e:
                logger.error("Error in TimelineEngine _on_transcription: %s", e, exc_info=True)

    def _build_display_timeline(self, window_seconds: float = 6.0) -> list[dict]:
        """
        Builds a windowed, speaker-merged timeline for live overlays
        without modifying or deleting the permanent history.
        """
        if not self._utterance_order:
            return []

        all_items = [self._utterances[uid] for uid in self._utterance_order]
        latest_end = max(item["end_time"] for item in all_items)

        # Only select recent utterances within window_seconds for the floating subtitle view
        recent_items = [
            item for item in all_items
            if (latest_end - item["end_time"]) <= window_seconds or item.get("status") == "partial"
        ]

        if not recent_items:
            recent_items = all_items[-1:]

        # Merge consecutive utterances from the same speaker
        merged: list[dict] = []
        for t in recent_items:
            if not merged:
                merged.append(t.copy())
                continue

            last = merged[-1]
            if last["speaker_id"] == t["speaker_id"]:
                gap = t["start_time"] - last["end_time"]
                if gap <= self.merge_gap_seconds and len(last["text"].split()) < 35:
                    last["text"] = (last["text"].strip() + " " + t["text"].strip()).strip()
                    last["end_time"] = max(last["end_time"], t["end_time"])
                    last["confidence"] = (last.get("confidence", 1.0) + t.get("confidence", 1.0)) / 2
                    last["status"] = t.get("status", last.get("status"))
                    last["words"] = last.get("words", []) + t.get("words", [])
                    continue

            merged.append(t.copy())

        return merged
