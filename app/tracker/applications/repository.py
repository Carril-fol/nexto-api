from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from tracker.applications.models import (
    Application,
    ApplicationPriority,
    ApplicationSort,
    ApplicationStatus,
    ApplicationStatusChange,
)
from tracker.shared.base.repository import BaseRepository

# Most important first; no priority goes last
# Compared through the column so the Enum type binds the stored member names
PRIORITY_RANK = case(
    *(
        (Application.priority == priority, rank)
        for rank, priority in enumerate(
            [
                ApplicationPriority.FAVORITE,
                ApplicationPriority.HIGH,
                ApplicationPriority.MEDIUM,
                ApplicationPriority.LOW,
            ]
        )
    ),
    else_=4,
)

# Status sorts in pipeline order because the values happen to be alphabetical
ORDER_BY = {
    ApplicationSort.NEWEST: (Application.created_at.desc(),),
    ApplicationSort.OLDEST: (Application.created_at.asc(),),
    ApplicationSort.UPDATED: (Application.updated_at.desc(),),
    ApplicationSort.COMPANY: (
        Application.company.asc().nulls_last(),
        Application.created_at.desc(),
    ),
    ApplicationSort.STATUS: (Application.status.asc(), Application.created_at.desc()),
    ApplicationSort.PRIORITY: (PRIORITY_RANK, Application.created_at.desc()),
}


class ApplicationsRepository(BaseRepository[Application]):
    def __init__(self, db: AsyncSession):
        super().__init__(Application, db)

    async def get_all_from_user(
        self,
        user_id: UUID,
        limit: int,
        offset: int,
        q: str | None = None,
        status: ApplicationStatus | None = None,
        priority: ApplicationPriority | None = None,
        sort: ApplicationSort = ApplicationSort.NEWEST,
    ) -> tuple[Sequence[Application], int]:
        base = select(Application).where(
            Application.user_id == user_id,
            Application.status != ApplicationStatus.DELETED,
        )
        if q:
            base = base.where(
                or_(
                    Application.position.icontains(q, autoescape=True),
                    Application.company.icontains(q, autoescape=True),
                )
            )
        if status:
            base = base.where(Application.status == status)
        if priority:
            base = base.where(Application.priority == priority)

        total = await self.db.scalar(select(func.count()).select_from(base.subquery()))

        result = await self.db.execute(
            base.order_by(*ORDER_BY[sort], Application.id).limit(limit).offset(offset)
        )
        return result.scalars().all(), total or 0

    async def count_all_status_from_user(
        self, user_id: UUID
    ) -> Sequence[tuple[ApplicationStatus, int]]:
        result = await self.db.execute(
            select(Application.status, func.count())
            .where(Application.user_id == user_id, Application.status != ApplicationStatus.DELETED)
            .group_by(Application.status)
        )
        return result.tuples().all()

    async def add_status_change(self, application: Application) -> None:
        self.db.add(
            ApplicationStatusChange(application_id=application.id, status=application.status)
        )
        await self.db.flush()

    async def get_status_history(self, application_id: UUID) -> Sequence[ApplicationStatusChange]:
        result = await self.db.execute(
            select(ApplicationStatusChange)
            .where(ApplicationStatusChange.application_id == application_id)
            .order_by(ApplicationStatusChange.changed_at)
        )
        return result.scalars().all()
