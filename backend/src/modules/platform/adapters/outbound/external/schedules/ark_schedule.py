"""
ArkScheduler: one interval job per worker that does the hourly backup work
(application/services/hourly_backup_work.py). The first worker of each hour
does it, the others skip their turn.
"""

import asyncio
import random

from src.modules.platform.adapters.outbound.external.ark.factory import create_ark_client
from src.modules.platform.adapters.outbound.external.ark.factory import create_hourly_backup_work
from src.modules.platform.infrastructure.config.settings import cfg
from src.modules.platform.infrastructure.interval_task import run_every
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.ark_client_port import IArkClient

_INTERVAL_SECONDS = 60 * 60
# Gives Ark time to start with the backend, and spreads the workers.
_FIRST_DELAY_SECONDS = 60.0
_JITTER_SECONDS = 300.0


class ArkScheduler:
    def start(self) -> list[asyncio.Task[None]]:
        """Starts the job as a background task and returns it, for the
        lifespan to supervise and cancel on shutdown; none without ARK_URL."""
        ark = create_ark_client()
        if ark is None:
            if not cfg.debug:
                log.warning("ARK_URL is not set, so Ark backs up nothing on this server.")
            return []
        return [asyncio.create_task(self._run(ark), name="ark-hourly")]

    @staticmethod
    async def _run(ark: IArkClient) -> None:
        await asyncio.sleep(_FIRST_DELAY_SECONDS + random.uniform(0, _JITTER_SECONDS))
        await run_every(_INTERVAL_SECONDS, create_hourly_backup_work(ark).run, "ark_hourly")
