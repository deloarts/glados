"""
Redis Pub/Sub subscriber for the live row-sync channel (glados:live).
Runs as a lifespan background task, one per app process, unlike EventWorker
(a Streams consumer group, which load-balances one message to one process),
Pub/Sub broadcasts every message to every subscriber, which is exactly what
live sync needs: each of the N gunicorn workers holds a disjoint set of SSE
connections, so every process must see every signal to reach its own clients.

No ack, no reclaim, no consumer group, Pub/Sub has none of that machinery. A
signal published while this process is disconnected from Redis is lost, and
the browsers do not notice, since their own streams stay open. So the
subscriber calls `on_resubscribed` once it listens again, and the hub asks
every client to read its data again.
"""

import asyncio
import json
from collections.abc import Callable

import redis
import redis.asyncio

from src.modules.platform.infrastructure.events.registry import LIVE_CHANNEL
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.live_signal import LiveSignal

_GET_MESSAGE_TIMEOUT_S = 1.0
_ERROR_BACKOFF_S = 5.0


class LiveEventSubscriber:
    """Subscribes to `channel` and hands each decoded batch of signals to
    `handler`, a plain sync callable run inline on the event loop: it only
    does dict lookups and Queue.put_nowait (see LiveHub.broadcast), and
    asyncio.Queue is not thread-safe, so it must never move to a worker
    thread."""

    def __init__(
        self,
        redis_client: redis.asyncio.Redis,
        handler: Callable[[list[LiveSignal]], None],
        channel: str = LIVE_CHANNEL,
        on_resubscribed: Callable[[], None] | None = None,
    ) -> None:
        self._redis = redis_client
        self._handler = handler
        self._channel = channel
        self._on_resubscribed = on_resubscribed
        self._was_lost = False

    async def run(self) -> None:
        try:
            while True:
                try:
                    await self._listen()
                except redis.RedisError:
                    self._was_lost = True
                    log.warning("Live subscriber: Redis error; retrying in %ss.", _ERROR_BACKOFF_S)
                    await asyncio.sleep(_ERROR_BACKOFF_S)
        except asyncio.CancelledError:
            log.info("Live subscriber stopped.")
            raise

    async def _listen(self) -> None:
        async with self._redis.pubsub() as pubsub:
            await pubsub.subscribe(self._channel)
            log.info("Live subscriber: listening on %r.", self._channel)
            if self._was_lost:
                self._was_lost = False
                self._resubscribed()
            # The client reconnects a short drop by itself and subscribes
            # again without an error, so only the connection tells of it.
            connection = pubsub.connection
            if connection is not None:
                connection.register_connect_callback(self._on_reconnect)
            try:
                while True:
                    message = await pubsub.get_message(
                        ignore_subscribe_messages=True, timeout=_GET_MESSAGE_TIMEOUT_S
                    )
                    if message is None:
                        continue
                    self._process(message["data"])
            finally:
                # The connection goes back to the pool and must not keep it.
                if connection is not None:
                    connection.deregister_connect_callback(self._on_reconnect)

    async def _on_reconnect(self, _connection: object) -> None:
        log.info("Live subscriber: the connection to Redis was renewed.")
        self._resubscribed()

    def _resubscribed(self) -> None:
        if self._on_resubscribed is None:
            return
        try:
            self._on_resubscribed()
        except Exception:
            log.exception("Live subscriber: asking the clients to resync failed.")

    def _process(self, data: str) -> None:
        try:
            signals = [LiveSignal(**fields) for fields in json.loads(data)]
        except (TypeError, ValueError, KeyError):
            log.debug("Live subscriber: dropping undecodable message: %r.", data)
            return

        try:
            self._handler(signals)
        except Exception:
            log.exception("Live subscriber: handler failed for %d signal(s).", len(signals))
