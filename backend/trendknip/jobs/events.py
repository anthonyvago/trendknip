"""Server-Sent Event broker.

The pipeline runs in a worker thread (ffmpeg, Whisper, and the face models are all
blocking), while SSE subscribers live on the web server's event loop. Every
publish therefore has to cross a thread boundary, which is what
``call_soon_threadsafe`` is doing here — calling ``queue.put_nowait`` directly
from the worker thread would corrupt the loop's internal state.

Each subscriber gets its own bounded queue. A slow client loses the oldest
events rather than growing memory without limit; progress is a stream of
snapshots, so a dropped intermediate frame costs nothing.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass, field
from typing import Any

#: Per-subscriber buffer. Deep enough to absorb a burst.
QUEUE_SIZE = 64

#: Emitted when no job event has occurred for this long, so proxies and browsers
#: don't time the connection out.
HEARTBEAT_S = 15.0

#: After one of these nothing follows.
FINAL_EVENTS = frozenset({"done", "failed", "cancelled"})


@dataclass
class Event:
    """One SSE message."""

    type: str
    job_id: str
    data: dict[str, Any] = field(default_factory=dict)


class EventBroker:
    """Fan-out of job events to any number of SSE subscribers."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[Event]]] = {}
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Record the loop that owns the subscriber queues.

        Called once at startup. Publishes from other threads are marshalled onto
        this loop.
        """
        self._loop = loop

    def publish(self, event: Event) -> None:
        """Publish an event from any thread."""
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        # Raises if the loop closed between the check above and this call.
        with contextlib.suppress(RuntimeError):
            loop.call_soon_threadsafe(self._publish_on_loop, event)

    def _publish_on_loop(self, event: Event) -> None:
        for queue in tuple(self._subscribers.get(event.job_id, ())):
            if queue.full():
                # The oldest goes, never the newest: that may be the final one.
                queue.get_nowait()
            queue.put_nowait(event)

    @contextlib.contextmanager
    def subscribe(self, job_id: str) -> Iterator[AsyncIterator[Event]]:
        """Collect the events of a job from this moment on.

        Subscribing and reading are separate steps, so a client can subscribe,
        read the current state, and miss nothing in between.
        """
        queue: asyncio.Queue[Event] = asyncio.Queue(maxsize=QUEUE_SIZE)
        self._subscribers.setdefault(job_id, set()).add(queue)
        try:
            yield self._read(queue, job_id)
        finally:
            remaining = self._subscribers[job_id]
            remaining.discard(queue)
            if not remaining:
                del self._subscribers[job_id]

    async def _read(self, queue: asyncio.Queue[Event], job_id: str) -> AsyncIterator[Event]:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=HEARTBEAT_S)
            except TimeoutError:
                event = Event("heartbeat", job_id)
            yield event
            if event.type in FINAL_EVENTS:
                return


#: Process-wide broker. A local single-process app has exactly one.
broker = EventBroker()
