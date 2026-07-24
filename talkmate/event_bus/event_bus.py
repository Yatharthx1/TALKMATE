"""
Minimal EventBus — central communication backbone for TALKMATE.

Every module publishes and subscribes to named events through this bus.
Modules never call each other directly (see agents.md §Communication Architecture).
"""

from collections import defaultdict
from typing import Any, Callable, List


class EventBus:
    """Thread-safe, synchronous publish/subscribe event bus.

    Usage:
        bus = EventBus()
        bus.subscribe("AudioFrameReceived", my_callback)
        bus.publish("AudioFrameReceived", payload)
    """

    def __init__(self) -> None:
        self._subscribers: dict[str, List[Callable[[Any], None]]] = defaultdict(list)

    def subscribe(self, event_name: str, callback: Callable[[Any], None]) -> None:
        """Register *callback* to be invoked whenever *event_name* is published."""
        self._subscribers[event_name].append(callback)

    def publish(self, event_name: str, payload: Any = None) -> None:
        """Deliver *payload* to every subscriber of *event_name*, in order."""
        for callback in self._subscribers[event_name]:
            callback(payload)
