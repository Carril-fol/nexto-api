from tracker.applications.exceptions import (
    ApplicationAccessDenied,
    ApplicationAlreadyHasThatStatus,
    ApplicationNotExists,
    InvalidApplicationStatus,
)
from tracker.applications.models import Application, ApplicationStatus
from tracker.applications.repository import ApplicationsRepository
from tracker.applications.schema import (
    ApplicationCreate,
    ApplicationDetail,
    ApplicationUpdate,
)
from tracker.curriculums.exceptions import CurriculumNotExists
from tracker.curriculums.repository import CurriculumsRepository
from tracker.shared.base.schema import Page, PageParams
from tracker.users.models import User


class ApplicationsService:
    def __init__(
        self, application_repo: ApplicationsRepository, curriculum_repo: CurriculumsRepository
    ):
        self.repo = application_repo
        self.curriculum_repo = curriculum_repo

    async def _check_curriculum_owner(self, curriculum_id, user_id):
        if curriculum_id is None:
            return
        curriculum = await self.curriculum_repo.get_by_id(curriculum_id)
        # Same 404 whether it doesn't exist or belongs to someone else: don't leak ids
        if not curriculum or curriculum.user_id != user_id:
            raise CurriculumNotExists()

    async def _get_application_by_id_or_raise(self, id, user_id):
        application = await self.repo.get_by_id(id)
        if not application:
            raise ApplicationNotExists()

        if application.user_id != user_id:
            raise ApplicationAccessDenied()

        return application

    async def create_job_application(self, data: ApplicationCreate, user: User):
        await self._check_curriculum_owner(data.curriculum_id, user.id)
        application = Application(user_id=user.id, **data.model_dump())
        await self.repo.create(application)

    async def update_job_application(self, id, data: ApplicationUpdate, user: User):
        if data.status == ApplicationStatus.DELETED:
            raise InvalidApplicationStatus()

        application = await self._get_application_by_id_or_raise(id, user.id)
        await self._check_curriculum_owner(data.curriculum_id, user.id)

        update_fields = data.model_dump(exclude_unset=True).items()
        for field, value in update_fields:
            setattr(application, field, value)

        await self.repo.update(application)

    async def delete_job_application(self, id, user: User):
        application = await self._get_application_by_id_or_raise(id, user.id)

        if application.status == ApplicationStatus.DELETED:
            raise ApplicationAlreadyHasThatStatus()

        application.status = ApplicationStatus.DELETED
        await self.repo.update(application)

    async def detail_job_application(self, id, user: User):
        application = await self._get_application_by_id_or_raise(id, user.id)
        return ApplicationDetail.model_validate(application).model_dump()

    async def get_all_job_applications(
        self, user: User, page: PageParams
    ) -> Page[ApplicationDetail]:
        applications, total = await self.repo.get_all_from_user(user.id, page.limit, page.offset)
        return Page[ApplicationDetail](
            items=[ApplicationDetail.model_validate(application) for application in applications],
            total=total,
            limit=page.limit,
            offset=page.offset,
        )

    async def search_job_applications(
        self, user: User, term: str, page: PageParams
    ) -> Page[ApplicationDetail]:
        applications, total = await self.repo.search_from_user(
            user.id, term, page.limit, page.offset
        )
        return Page[ApplicationDetail](
            items=[ApplicationDetail.model_validate(application) for application in applications],
            total=total,
            limit=page.limit,
            offset=page.offset,
        )

    async def count_all_status_job_applications(self, user: User) -> dict[ApplicationStatus, int]:
        postulations = await self.repo.count_all_status_from_user(user.id)
        return dict(postulations)