"""Bus d'événements en mémoire pour le SSE.

Un seul processus Django suffit pour la démo. `publish` est appelé depuis des
threads (gRPC, vues sync) et pousse vers les queues asyncio des abonnés.
"""
import asyncio
import threading
from datetime import datetime, timezone


class EventBroker:
    def __init__(self):
        self._queues: set[asyncio.Queue] = set()
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None

    async def subscribe(self):
        loop = asyncio.get_running_loop()
        self._loop = loop
        queue: asyncio.Queue = asyncio.Queue(maxsize=100)
        with self._lock:
            self._queues.add(queue)
        try:
            while True:
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield {"type": "ping", "ts": datetime.now(timezone.utc).isoformat()}
                    continue
                yield message
        finally:
            with self._lock:
                self._queues.discard(queue)

    def publish(self, municipality: str, event_type: str, payload: dict) -> None:
        message = {
            "type": event_type,
            "municipality": municipality,
            "payload": payload,
            "ts": datetime.now(timezone.utc).isoformat(),
        }
        with self._lock:
            queues = list(self._queues)
        loop = self._loop
        for queue in queues:
            if loop is not None and loop.is_running():
                loop.call_soon_threadsafe(self._safe_put, queue, message)
            else:
                self._safe_put(queue, message)

    @staticmethod
    def _safe_put(queue: asyncio.Queue, message: dict) -> None:
        try:
            queue.put_nowait(message)
        except asyncio.QueueFull:
            pass


broker = EventBroker()


def publish(municipality: str, event_type: str, payload: dict) -> None:
    broker.publish(municipality, event_type, payload)
