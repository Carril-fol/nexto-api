from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from tracker.applications.models import Application, ApplicationStatus
from tracker.shared.base.repository import BaseRepository


class ApplicationsRepository(BaseRepository[Application]):
    def __init__(self, db: AsyncSession):
        super().__init__(Application, db)

    async def get_all_from_user(
        self, user_id: UUID, limit: int, offset: int
    ) -> tuple[Sequence[Application], int]:
        base = select(Application).where(
            Application.user_id == user_id,
            Application.status != ApplicationStatus.DELETED,
        )

        total = await self.db.scalar(select(func.count()).select_from(base.subquery()))

        result = await self.db.execute(
            base.order_by(Application.created_at.desc(), Application.id).limit(limit).offset(offset)
        )
        return result.scalars().all(), total or 0

    async def search_from_user(
        self, user_id: UUID, term: str, limit: int, offset: int
    ) -> tuple[Sequence[Application], int]:
        base = select(Application).where(
            Application.user_id == user_id,
            Application.status != ApplicationStatus.DELETED,
            or_(
                Application.position.icontains(term, autoescape=True),
                Application.company.icontains(term, autoescape=True),
            ),
        )

        total = await self.db.scalar(select(func.count()).select_from(base.subquery()))

        result = await self.db.execute(
            base.order_by(Application.created_at.desc(), Application.id).limit(limit).offset(offset)
        )
        return result.scalars().all(), total or 0

    async def count_all_status_from_user(self, user_id: UUID) -> Sequence[tuple[ApplicationStatus, int]]:
        result = await self.db.execute(
            select(Application.status, func.count())
            .where(Application.user_id == user_id, Application.status != ApplicationStatus.DELETED)
            .group_by(Application.status)
        )
        return result.tuples().all()
