"""
Minimal EventBus — central communication backbone for TALKMATE.

Every module publishes and subscribes to named events through this bus.
Modules never call each other directly (see agents.md §Communication Architecture).
"""

import logging
import threading
from collections import defaultdict
from typing import Any, Callable, List

logger = logging.getLogger("talkmate.event_bus")


class EventBus:
    """Thread-safe, synchronous publish/subscribe event bus.

    Usage:
        bus = EventBus()
        bus.subscribe("AudioFrameReceived", my_callback)
        bus.publish("AudioFrameReceived", payload)
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._subscribers: dict[str, List[Callable[[Any], None]]] = defaultdict(list)

    def subscribe(self, event_name: str, callback: Callable[[Any], None]) -> None:
        """Register *callback* to be invoked whenever *event_name* is published."""
        with self._lock:
            if callback not in self._subscribers[event_name]:
                self._subscribers[event_name].append(callback)

    def unsubscribe(self, event_name: str, callback: Callable[[Any], None]) -> None:
        """Unregister *callback* for *event_name*."""
        with self._lock:
            if callback in self._subscribers[event_name]:
                self._subscribers[event_name].remove(callback)

    def publish(self, event_name: str, payload: Any = None) -> None:
        """Deliver *payload* to every subscriber of *event_name*, in order.

        Exceptions in individual callbacks are caught and logged so one
        faulty subscriber never starves other subscribers or crashes the caller.
        """
        with self._lock:
            subscribers_copy = list(self._subscribers.get(event_name, []))

        for callback in subscribers_copy:
            try:
                callback(payload)
            except Exception as e:
                logger.error(
                    "Error executing subscriber %r for event %s: %s",
                    callback,
                    event_name,
                    e,
                    exc_info=True,
                )

