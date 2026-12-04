from uuid import UUID

from tracker.applications.exceptions import ApplicationNotExists
from tracker.applications.models import ApplicationStatus
from tracker.applications.repository import ApplicationsRepository
from tracker.interviews.exceptions import InterviewNotExists
from tracker.interviews.models import Interview
from tracker.interviews.repository import InterviewsRepository
from tracker.interviews.schema import (
    InterviewCreate,
    InterviewDetail,
    InterviewUpdate,
    InterviewWithApplication,
)
from tracker.users.models import User


class InterviewsService:
    def __init__(self, repo: InterviewsRepository, application_repo: ApplicationsRepository):
        self.repo = repo
        self.application_repo = application_repo

    async def _owns_application(self, application_id: UUID, user_id: UUID) -> bool:
        application = await self.application_repo.get_by_id(application_id)
        return bool(
            application
            and application.user_id == user_id
            and application.status != ApplicationStatus.DELETED
        )

    async def _get_interview_or_raise(self, id: UUID, user_id: UUID) -> Interview:
        interview = await self.repo.get_by_id(id)
        # Same 404 for missing and someone else's: don't leak which ids exist
        if not interview or not await self._owns_application(interview.application_id, user_id):
            raise InterviewNotExists()
        return interview

    async def create_interview(self, data: InterviewCreate, user: User) -> None:
        if not await self._owns_application(data.application_id, user.id):
            raise ApplicationNotExists()
        await self.repo.create(Interview(**data.model_dump()))

    async def update_interview(self, id: UUID, data: InterviewUpdate, user: User) -> None:
        interview = await self._get_interview_or_raise(id, user.id)
        # Both columns are NOT NULL: a null in the body means "leave it as is"
        for field, value in data.model_dump(exclude_unset=True, exclude_none=True).items():
            setattr(interview, field, value)
        await self.repo.update(interview)

    async def delete_interview(self, id: UUID, user: User) -> None:
        interview = await self._get_interview_or_raise(id, user.id)
        await self.repo.delete(interview.id)

    async def detail_interview(self, id: UUID, user: User) -> InterviewDetail:
        interview = await self._get_interview_or_raise(id, user.id)
        return InterviewDetail.model_validate(interview)

    async def get_application_interviews(
        self, application_id: UUID, user: User
    ) -> list[InterviewDetail]:
        if not await self._owns_application(application_id, user.id):
            raise ApplicationNotExists()
        interviews = await self.repo.get_all_from_application(application_id)
        return [InterviewDetail.model_validate(interview) for interview in interviews]

    async def get_user_interviews(self, user: User) -> list[InterviewWithApplication]:
        rows = await self.repo.get_all_from_user(user.id)
        return [
            InterviewWithApplication(
                **InterviewDetail.model_validate(interview).model_dump(),
                position=position,
                company=company,
            )
            for interview, position, company in rows
        ]
