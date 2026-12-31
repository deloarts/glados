"""
Unit tests for the pending-messages metric: it asks Redis for every consumer
group a worker runs for, and a group Redis does not know is left out instead of
dropping the whole metric.
"""

import pytest
import redis

from src.modules.platform.infrastructure.events.registry import CONSUMER_GROUPS
from src.read.adapters.outbound.persistence import metrics_source as mod


class FakeProbeClient:
    def __init__(self, unknown: str | None = None) -> None:
        self.asked: list[str] = []
        self._unknown = unknown

    async def xpending(self, stream: str, group: str) -> dict[str, int]:
        self.asked.append(group)
        if group == self._unknown:
            raise redis.ResponseError("NOGROUP No such key or consumer group")
        return {"pending": 3}


async def _pending(monkeypatch: pytest.MonkeyPatch, client: FakeProbeClient) -> dict[str, int]:
    monkeypatch.setattr(mod, "_get_metrics_redis_client", lambda: client)
    return await mod.SqlAlchemyRedisMetricsSource().event_stream_pending()


async def test_the_pending_metric_asks_for_every_consumer_group(monkeypatch):
    client = FakeProbeClient()

    pending = await _pending(monkeypatch, client)

    assert client.asked == list(CONSUMER_GROUPS)
    assert pending == dict.fromkeys(CONSUMER_GROUPS, 3)


async def test_a_group_redis_does_not_know_is_left_out(monkeypatch):
    pending = await _pending(monkeypatch, FakeProbeClient(unknown="schedule"))

    assert set(pending) == set(CONSUMER_GROUPS) - {"schedule"}
