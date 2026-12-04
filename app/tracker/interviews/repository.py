from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tracker.applications.models import Application, ApplicationStatus
from tracker.interviews.models import Interview
from tracker.shared.base.repository import BaseRepository


class InterviewsRepository(BaseRepository[Interview]):
    def __init__(self, db: AsyncSession):
        super().__init__(Interview, db)

    async def get_all_from_application(self, application_id: UUID) -> Sequence[Interview]:
        result = await self.db.execute(
            select(Interview)
            .where(Interview.application_id == application_id)
            .order_by(Interview.scheduled_at, Interview.id)
        )
        return result.scalars().all()

    async def get_all_from_user(self, user_id: UUID) -> Sequence[tuple[Interview, str, str | None]]:
        result = await self.db.execute(
            select(Interview, Application.position, Application.company)
            .join(Application, Interview.application_id == Application.id)
            .where(Application.user_id == user_id, Application.status != ApplicationStatus.DELETED)
            .order_by(Interview.scheduled_at, Interview.id)
        )
        return result.tuples().all()
