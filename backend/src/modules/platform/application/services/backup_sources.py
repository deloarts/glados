"""Tells Ark where Glados's files are: on every start, after every storage change and hourly."""

import asyncio
from collections.abc import Sequence

from src.modules.platform.domain.entities.ark import ArkError
from src.modules.platform.domain.entities.backup_sources import Source
from src.modules.platform.domain.entities.backup_sources import SourceCheck
from src.modules.platform.domain.entities.backup_sources import fingerprint
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.ark_client_port import IArkClient
from src.modules.platform.ports.outbound.backup_sources_port import ISourceGeneration
from src.modules.platform.ports.outbound.backup_sources_port import ISourceProvider

# Ark checks one list at a time and answers state_busy meanwhile.
BUSY_RETRIES = 3
BUSY_WAIT_SECONDS = 2.0


class SourceSync:
    def __init__(
        self,
        ark: IArkClient,
        provider: ISourceProvider,
        generation: ISourceGeneration,
        key: bytes,
        *,
        busy_wait: float = BUSY_WAIT_SECONDS,
    ) -> None:
        self._ark = ark
        self._provider = provider
        self._generation = generation
        self._key = key
        self._busy_wait = busy_wait

    async def send(self) -> list[SourceCheck]:
        """Sends the full list, with a new generation when it changed.

        The same list with the same generation only confirms it, so every
        process may send whenever it likes. After a restore the stored
        generation may be older than Ark's; Ark answers ``stale_generation``
        and the list is sent again above the generation Ark holds, because the
        restored data is what decides where the files are. Raises ``ArkError``.
        """
        sources = await self._provider.sources()
        stamp = fingerprint(sources, self._key)
        generation = await self._generation.bump_if_changed(stamp)
        try:
            return await self._put(generation, sources)
        except ArkError as exc:
            if exc.code != "stale_generation":
                raise
        held = (await self._ark.get_sources()).generation
        generation = await self._generation.raise_to(held + 1, stamp)
        log.info("Ark held a newer source list; sending again as generation %d", generation)
        return await self._put(generation, sources)

    async def _put(self, generation: int, sources: Sequence[Source]) -> list[SourceCheck]:
        for attempt in range(BUSY_RETRIES):
            try:
                return await self._ark.put_sources(generation, sources)
            except ArkError as exc:
                if exc.code != "state_busy" or attempt == BUSY_RETRIES - 1:
                    raise
                await asyncio.sleep(self._busy_wait)
        raise AssertionError("unreachable")
