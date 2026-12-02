from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tracker.curriculums.models import Curriculum
from tracker.shared.base.repository import BaseRepository


class CurriculumsRepository(BaseRepository[Curriculum]):
    def __init__(self, db: AsyncSession):
        super().__init__(Curriculum, db)

    async def get_all_from_user(self, user_id: UUID) -> Sequence[Curriculum]:
        result = await self.db.execute(
            select(Curriculum)
            .where(Curriculum.user_id == user_id)
            .order_by(Curriculum.created_at.desc(), Curriculum.id)
        )
        return result.scalars().all()

    async def get_all_file_keys(self) -> set[str]:
        result = await self.db.execute(select(Curriculum.file_key))
        return set(result.scalars().all())
