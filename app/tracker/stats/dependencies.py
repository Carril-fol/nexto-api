from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from tracker.shared.core.database import get_async_db
from tracker.stats.repository import StatsRepository
from tracker.stats.service import StatsService


def get_stats_repo(
    db: Annotated[AsyncSession, Depends(get_async_db, scope="function")],
) -> StatsRepository:
    return StatsRepository(db)


def get_stats_service(
    repo: Annotated[StatsRepository, Depends(get_stats_repo)],
) -> StatsService:
    return StatsService(repo)


StatsServiceDep = Annotated[StatsService, Depends(get_stats_service)]
