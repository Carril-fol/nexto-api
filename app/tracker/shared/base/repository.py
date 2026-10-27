from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


class BaseRepository[T]:
    def __init__(self, model: type[T], db: AsyncSession):
        self.model = model
        self.db = db

    async def get_by_id(self, id: UUID) -> T | None:
        return await self.db.get(self.model, id)

    async def get_all(self) -> list[T]:
        result = await self.db.execute(select(self.model))
        return result.scalars().all()

    async def delete(self, id: UUID) -> bool:
        obj = await self.get_by_id(id)
        if obj:
            await self.db.delete(obj)
            await self.db.flush()
            return True
        return False

    async def create(self, entity):
        self.db.add(entity)
        await self.db.flush()
        return entity

    async def update(self, entity):
        await self.db.flush()
        return entity
