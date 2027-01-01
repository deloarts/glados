"""
The morning digest of the lot promises for the planners, everyone holding
write:production_plan: how many open lots are red, yellow or unknown, which
ones, and which have been red or green since the last day, a lot that got its
first promise then included.

It runs once a day from the planning settings' digest time on, local to the
tenant. The marker that it ran is the notification itself: each recipient's
row carries the day in its source event id, and the notification table
holds that pair once, so a second worker, a retry or a later tick on the
same day adds nothing. A tick after the digest finds those rows and stops,
so a planner added later that day gets the next one. A planner can delete
the row, so the day is also claimed in Redis just before the commit, and a
tick that finds the day claimed takes its rows back. A day without open
lots or without a planner leaves no row, and each tick looks again. The
digest exists in the app every day; it is also mailed when the planning
settings turn that on and mail is enabled globally, and only to the
recipients whose row was new.
"""

from dataclasses import dataclass
from datetime import date
from datetime import datetime
from datetime import timedelta

from src.modules.fulfillment.domain.entities.promise_status import LotPromiseStatus
from src.modules.fulfillment.domain.value_objects.promise_status import PromiseStatus
from src.modules.fulfillment.ports.outbound.fulfillment_settings_repository import (
    IFulfillmentSettingsRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.production_lot_repository import (
    IProductionLotRepository,
)
from src.modules.fulfillment.ports.outbound.repositories.promise_status_repository import (
    IPromiseStatusRepository,
)
from src.modules.platform.application.services.paging import fetch_all
from src.modules.platform.application.services.tenant_timezone import tenant_zone
from src.modules.platform.const import MAX_PAGE_SIZE
from src.modules.platform.domain.entities.notification import make_notification
from src.modules.platform.domain.entities.user import User
from src.modules.platform.domain.value_objects.mail_template_kind import MailTemplateKind
from src.modules.platform.domain.value_objects.notification_type import NotificationType
from src.modules.platform.domain.value_objects.permission import Permission
from src.modules.platform.infrastructure.logging.logger import log
from src.modules.platform.ports.outbound.mail_service_port import IMailService
from src.modules.platform.ports.outbound.replay_guard_port import IReplayGuard
from src.modules.platform.ports.outbound.repositories.notification_repository import (
    INotificationRepository,
)
from src.modules.platform.ports.outbound.repositories.user_repository import IUserRepository
from src.modules.platform.ports.outbound.repositories.user_repository import UserFilterDto
from src.modules.platform.ports.outbound.unit_of_work_port import IUnitOfWork
from src.shared_kernel.domain.services.clock import as_utc
from src.shared_kernel.domain.services.clock import now_utc

# How many lot numbers a digest names per colour before it only counts.
_NAMED_LOTS = 20

# How long a day stays claimed. The key names the tenant's day, which is over
# well before that.
_CLAIM_SECONDS = 36 * 60 * 60


def digest_source_event_id(day: date) -> str:
    return f"promise-digest:{day.isoformat()}"


@dataclass(frozen=True)
class PromiseDigest:
    day: date
    red: list[str]
    yellow: list[str]
    unknown: list[str]
    turned_red: list[str]
    turned_green: list[str]
    open_count: int

    def message(self) -> str:
        """The digest as one plain sentence block, the in-app text."""
        if not self.red and not self.yellow and not self.unknown:
            text = f"All {self.open_count} open lot(s) are on track."
        else:
            parts = [
                f"{len(self.red)} red{_named(self.red)}",
                f"{len(self.yellow)} yellow{_named(self.yellow)}",
                f"{len(self.unknown)} unknown{_named(self.unknown)}",
            ]
            text = f"Of {self.open_count} open lot(s): " + "; ".join(parts) + "."
        if self.turned_red:
            text += f" Red since yesterday: {', '.join(self.turned_red)}."
        if self.turned_green:
            text += f" Green since yesterday: {', '.join(self.turned_green)}."
        return text


def _named(numbers: list[str]) -> str:
    if not numbers:
        return ""
    shown = ", ".join(numbers[:_NAMED_LOTS])
    more = f" and {len(numbers) - _NAMED_LOTS} more" if len(numbers) > _NAMED_LOTS else ""
    return f" ({shown}{more})"


class SendPromiseDigest:
    def __init__(
        self,
        promises: IPromiseStatusRepository,
        lots: IProductionLotRepository,
        settings: IFulfillmentSettingsRepository,
        users: IUserRepository,
        notifications: INotificationRepository,
        mail: IMailService | None,
        replay_guard: IReplayGuard,
        *,
        uow: IUnitOfWork,
    ) -> None:
        self._promises = promises
        self._lots = lots
        self._settings = settings
        self._users = users
        self._notifications = notifications
        self._mail = mail
        self._replay_guard = replay_guard
        self._uow = uow

    async def execute(self, now: datetime | None = None) -> int:
        """Sends today's digest unless it is too early or it went out
        already, and returns how many planners received it now."""
        moment = as_utc(now or now_utc())
        zone = await tenant_zone(self._settings)
        local_now = moment.astimezone(zone)
        planning = await self._settings.get_planning()
        if local_now.time() < planning.digest_time:
            return 0
        if await self._notifications.exists_by_source_event_id(
            digest_source_event_id(local_now.date())
        ):
            return 0
        statuses = [s for s in await self._promises.get_all_lot_statuses() if s.frozen_at is None]
        if not statuses:
            return 0
        digest = await self._digest(local_now.date(), statuses, moment)
        recipients = await self._recipients()
        received: list[User] = []
        for user in recipients:
            inserted = await self._notifications.add_for_event(
                make_notification(
                    user.id,
                    NotificationType.PROMISE_DIGEST,
                    "Promises this morning",
                    digest.message(),
                    source_event_id=digest_source_event_id(digest.day),
                )
            )
            if inserted:
                received.append(user)
        if received and not await self._replay_guard.consume_once(
            digest_source_event_id(digest.day), _CLAIM_SECONDS
        ):
            # Every planner deleted today's row, so it did go out already. A
            # commit that failed after the claim ends here too: the job has
            # logged that error, and the digest of the day is lost.
            await self._uow.rollback()
            return 0
        await self._uow.commit()
        if received and planning.digest_mail_enabled and await self._mail_enabled():
            for user in received:
                await self._send(user, digest)
        if received:
            log.info(f"Promise digest of {digest.day.isoformat()} sent to {len(received)} user(s).")
        return len(received)

    async def _digest(
        self, day: date, statuses: list[LotPromiseStatus], now: datetime
    ) -> PromiseDigest:
        numbers = {
            lot.id: lot.lot_number
            for lot in await self._lots.get_by_ids(
                sorted(s.lot_id for s in statuses), facts_only=True
            )
        }
        since = now - timedelta(days=1)

        def of(status: PromiseStatus, recent: bool = False) -> list[str]:
            return sorted(
                numbers[s.lot_id]
                for s in statuses
                if s.status == status
                and s.lot_id in numbers
                and (not recent or as_utc(s.status_since) >= since)
            )

        return PromiseDigest(
            day=day,
            red=of(PromiseStatus.RED),
            yellow=of(PromiseStatus.YELLOW),
            unknown=of(PromiseStatus.UNKNOWN),
            turned_red=of(PromiseStatus.RED, recent=True),
            turned_green=of(PromiseStatus.GREEN, recent=True),
            open_count=len(statuses),
        )

    async def _recipients(self) -> list[User]:
        users = self._users
        active = await fetch_all(
            lambda skip, limit: users.get_multi(
                UserFilterDto(is_active=True, is_service_account=False, skip=skip, limit=limit)
            ),
            MAX_PAGE_SIZE,
        )
        return [
            u
            for u in active
            if not u.is_systemuser and u.has_permission(Permission.WRITE_PRODUCTION_PLAN)
        ]

    async def _mail_enabled(self) -> bool:
        if self._mail is None:
            return False
        features = await self._settings.get_features()
        if not features.enable_email_notifications:
            return False
        return (await self._settings.get_mail()).enabled

    async def _send(self, user: User, digest: PromiseDigest) -> None:
        assert self._mail is not None
        try:
            await self._mail.send_system_mail(
                MailTemplateKind.PROMISE_DIGEST,
                to=user.email,
                language=user.language,
                full_name=user.full_name,
                day=digest.day.isoformat(),
                red_lots=digest.red,  # type: ignore[arg-type]
                yellow_lots=digest.yellow,  # type: ignore[arg-type]
                unknown_lots=digest.unknown,  # type: ignore[arg-type]
                turned_red=digest.turned_red,  # type: ignore[arg-type]
                open_count=str(digest.open_count),
            )
        except Exception:
            log.exception("Failed to send the promise digest to user id=%s.", user.id)
