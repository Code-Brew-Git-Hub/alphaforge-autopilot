from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable, DefaultDict, List


class EventBus:
    """Small in-process event bus for future role modules.

    The first scaffold does not rely on complex async orchestration. This bus gives
    modules a common extension point without introducing microservices.
    """

    def __init__(self) -> None:
        self._handlers: DefaultDict[str, List[Callable[[Any], None]]] = defaultdict(list)

    def subscribe(self, event_type: str, handler: Callable[[Any], None]) -> None:
        self._handlers[event_type].append(handler)

    def publish(self, event_type: str, payload: Any) -> None:
        for handler in list(self._handlers.get(event_type, [])):
            handler(payload)
