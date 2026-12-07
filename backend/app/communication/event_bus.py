import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator

from app.communication.messages import WorkflowEvent


class WorkflowEventBus:
    """In-process async pub/sub event bus for workflow telemetry and SSE streams."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[WorkflowEvent]]] = defaultdict(set)
        self._history: dict[str, list[WorkflowEvent]] = defaultdict(list)

    async def publish(self, event: WorkflowEvent) -> None:
        self._history[event.workflow_id].append(event)
        queues = list(self._subscribers.get(event.workflow_id, ()))
        for queue in queues:
            await queue.put(event)

    def get_history(self, workflow_id: str) -> list[WorkflowEvent]:
        return list(self._history.get(workflow_id, ()))

    async def subscribe(self, workflow_id: str) -> AsyncIterator[WorkflowEvent]:
        queue: asyncio.Queue[WorkflowEvent] = asyncio.Queue()
        self._subscribers[workflow_id].add(queue)
        try:
            while True:
                event = await queue.get()
                yield event
        finally:
            self._subscribers[workflow_id].discard(queue)
            if not self._subscribers[workflow_id]:
                self._subscribers.pop(workflow_id, None)


_event_bus = WorkflowEventBus()


def get_event_bus() -> WorkflowEventBus:
    return _event_bus
