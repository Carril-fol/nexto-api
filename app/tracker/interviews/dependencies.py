from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from tracker.applications.dependencies import get_applications_repo
from tracker.applications.repository import ApplicationsRepository
from tracker.interviews.repository import InterviewsRepository
from tracker.interviews.service import InterviewsService
from tracker.shared.core.database import get_async_db


def get_interviews_repo(
    db: Annotated[AsyncSession, Depends(get_async_db, scope="function")],
) -> InterviewsRepository:
    return InterviewsRepository(db)


def get_interviews_service(
    repo: Annotated[InterviewsRepository, Depends(get_interviews_repo)],
    application_repo: Annotated[ApplicationsRepository, Depends(get_applications_repo)],
) -> InterviewsService:
    return InterviewsService(repo, application_repo)


InterviewsServiceDep = Annotated[InterviewsService, Depends(get_interviews_service)]
