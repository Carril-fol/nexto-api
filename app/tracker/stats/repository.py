from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from tracker.applications.models import Application, ApplicationStatus, ApplicationStatusChange
from tracker.shared.base.repository import BaseRepository

# The company answered: anything past "applied" except the user withdrawing
RESPONSES = (ApplicationStatus.INTERVIEW, ApplicationStatus.OFFER, ApplicationStatus.REJECTED)


class StatsRepository(BaseRepository[Application]):
    def __init__(self, db):
        super().__init__(Application, db)

    def _mine(self, user_id: UUID):
        return (Application.user_id == user_id, Application.status != ApplicationStatus.DELETED)

    async def get_created_dates(self, user_id: UUID) -> Sequence[tuple[UUID, datetime]]:
        result = await self.db.execute(
            select(Application.id, Application.created_at).where(*self._mine(user_id))
        )
        return result.tuples().all()

    async def get_first_responses(self, user_id: UUID) -> Sequence[tuple[UUID, datetime]]:
        """When each application first got a response, for those that got one."""
        result = await self.db.execute(
            select(
                ApplicationStatusChange.application_id, func.min(ApplicationStatusChange.changed_at)
            )
            .join(Application, ApplicationStatusChange.application_id == Application.id)
            .where(*self._mine(user_id), ApplicationStatusChange.status.in_(RESPONSES))
            .group_by(ApplicationStatusChange.application_id)
        )
        return result.tuples().all()
