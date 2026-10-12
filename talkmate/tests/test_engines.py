"""
Comprehensive tests for EventBus, SpeakerRegistry, TimelineEngine, and ConfigManager.
"""

from __future__ import annotations

import threading
import unittest
import numpy as np

from talkmate.event_bus import EventBus
from talkmate.speaker_engine.speaker_registry import SpeakerRegistry
from talkmate.timeline_engine.timeline_engine import TimelineEngine
from talkmate.config.config_manager import ConfigManager


class TestEventBus(unittest.TestCase):
    def test_publish_subscribe(self):
        bus = EventBus()
        received = []
        bus.subscribe("TestEvent", received.append)
        bus.publish("TestEvent", {"data": 123})
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0]["data"], 123)

    def test_unsubscribe(self):
        bus = EventBus()
        received = []
        callback = received.append
        bus.subscribe("TestEvent", callback)
        bus.publish("TestEvent", "first")
        bus.unsubscribe("TestEvent", callback)
        bus.publish("TestEvent", "second")
        self.assertEqual(received, ["first"])

    def test_fault_tolerant_subscribers(self):
        """A subscriber raising an unhandled exception must not crash other subscribers."""
        bus = EventBus()
        called = []

        def failing_sub(payload):
            raise RuntimeError("Boom!")

        def succeeding_sub(payload):
            called.append(payload)

        bus.subscribe("Event", failing_sub)
        bus.subscribe("Event", succeeding_sub)

        # Should not raise
        bus.publish("Event", "hello")
        self.assertEqual(called, ["hello"])

    def test_concurrent_publish_and_subscribe(self):
        bus = EventBus()
        success = True

        def worker():
            for i in range(100):
                cb = lambda x: None
                bus.subscribe("Burst", cb)
                bus.publish("Burst", i)
                bus.unsubscribe("Burst", cb)

        threads = [threading.Thread(target=worker) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()


class TestSpeakerRegistry(unittest.TestCase):
    def test_identify(self):
        registry = SpeakerRegistry()

        # Synthetic 192-dim voice vector for Speaker 1
        vec1 = np.ones(192, dtype=np.float32)
        spk_id1, spk_name1 = registry.identify(vec1)
        self.assertEqual(spk_id1, "spk_001")
        self.assertEqual(spk_name1, "Speaker 1")

        # Slightly noisy version of same speaker should match
        noisy_vec1 = vec1 + np.random.normal(0, 0.05, 192).astype(np.float32)
        spk_id1_again, _ = registry.identify(noisy_vec1)
        self.assertEqual(spk_id1_again, "spk_001")

        # Orthogonal voice vector should register as Speaker 2
        vec2 = np.zeros(192, dtype=np.float32)
        vec2[:96] = -1.0
        vec2[96:] = 1.0
        spk_id2, spk_name2 = registry.identify(vec2)
        self.assertEqual(spk_id2, "spk_002")


class TestTimelineEngine(unittest.TestCase):
    def test_append_only_history(self):
        bus = EventBus()
        timeline = TimelineEngine(bus, merge_gap_seconds=1.5)

        # Add 3 utterances spread over 30 seconds
        bus.publish("TranscriptionCompleted", {
            "utterance_id": "u1",
            "speaker_id": "spk_001",
            "speaker_name": "Alice",
            "text": "Hello world.",
            "confidence": 0.95,
            "start_time": 0.0,
            "end_time": 2.0,
            "status": "final"
        })

        bus.publish("TranscriptionCompleted", {
            "utterance_id": "u2",
            "speaker_id": "spk_002",
            "speaker_name": "Bob",
            "text": "Hey Alice!",
            "confidence": 0.90,
            "start_time": 5.0,
            "end_time": 7.0,
            "status": "final"
        })

        bus.publish("TranscriptionCompleted", {
            "utterance_id": "u3",
            "speaker_id": "spk_001",
            "speaker_name": "Alice",
            "text": "How are you doing today?",
            "confidence": 0.98,
            "start_time": 30.0,
            "end_time": 33.0,
            "status": "final"
        })

        # Canonical history must contain all 3 utterances (NEVER deleted)
        history = timeline.get_history()
        self.assertEqual(len(history), 3)
        self.assertEqual(history[0]["utterance_id"], "u1")
        self.assertEqual(history[1]["utterance_id"], "u2")
        self.assertEqual(history[2]["utterance_id"], "u3")

        # Clear timeline
        timeline.clear()
        self.assertEqual(len(timeline.get_history()), 0)


if __name__ == "__main__":
    unittest.main()
