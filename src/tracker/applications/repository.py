from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from tracker.shared.base.repository import BaseRepository
from tracker.applications.models import Application, ApplicationStatus


class ApplicationsRepository(BaseRepository[Application]):

    def __init__(self, db: AsyncSession):
        super().__init__(Application, db)

    async def get_all_from_user(self, user_id: UUID, limit: int, offset: int) -> tuple[Sequence[Application], int]:
        base = select(Application).where(
            Application.user_id == user_id,
            Application.status != ApplicationStatus.DELETED,
        )

        total = await self.db.scalar(select(func.count()).select_from(base.subquery()))

        result = await self.db.execute(
            base.order_by(Application.created_at.desc(), Application.id)
            .limit(limit)
            .offset(offset)
        )
        return result.scalars().all(), total or 0