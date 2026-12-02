from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from tracker.applications.repository import ApplicationsRepository
from tracker.applications.service import ApplicationsService
from tracker.curriculums.dependencies import get_curriculums_repo
from tracker.curriculums.repository import CurriculumsRepository
from tracker.shared.core.database import get_async_db


def get_applications_repo(
    db: Annotated[AsyncSession, Depends(get_async_db, scope="function")],
) -> ApplicationsRepository:
    return ApplicationsRepository(db)


def get_applications_service(
    repo: Annotated[ApplicationsRepository, Depends(get_applications_repo)],
    curriculum_repo: Annotated[CurriculumsRepository, Depends(get_curriculums_repo)],
) -> ApplicationsService:
    return ApplicationsService(repo, curriculum_repo)


ApplicationsServiceDep = Annotated[ApplicationsService, Depends(get_applications_service)]
