from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from tracker.curriculums.repository import CurriculumsRepository
from tracker.curriculums.service import CurriculumsService
from tracker.shared.core.database import get_async_db


def get_curriculums_repo(
    db: Annotated[AsyncSession, Depends(get_async_db, scope="function")],
) -> CurriculumsRepository:
    return CurriculumsRepository(db)


def get_curriculums_service(
    repo: Annotated[CurriculumsRepository, Depends(get_curriculums_repo)],
) -> CurriculumsService:
    return CurriculumsService(repo)


CurriculumsServiceDep = Annotated[CurriculumsService, Depends(get_curriculums_service)]
