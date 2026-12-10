from datetime import timedelta, timezone

from tracker.applications.exceptions import (
    ApplicationNotExists,
    InvalidApplicationStatus,
)
from tracker.applications.helper import build_applications_xlsx
from tracker.applications.models import Application, ApplicationStatus
from tracker.applications.repository import ApplicationsRepository
from tracker.applications.schema import (
    ApplicationCreate,
    ApplicationDetail,
    ApplicationExportFilters,
    ApplicationFilters,
    ApplicationStatusChangeDetail,
    ApplicationUpdate,
)
from tracker.curriculums.exceptions import CurriculumNotExists
from tracker.curriculums.repository import CurriculumsRepository
from tracker.shared.base.schema import Page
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
        # Same 404 for missing, soft-deleted or someone else's: don't leak which ids exist
        if (
            not application
            or application.status == ApplicationStatus.DELETED
            or application.user_id != user_id
        ):
            raise ApplicationNotExists()
        return application

    async def create_job_application(self, data: ApplicationCreate, user: User):
        await self._check_curriculum_owner(data.curriculum_id, user.id)
        application = Application(user_id=user.id, **data.model_dump())
        await self.repo.create(application)
        await self.repo.add_status_change(application)

    async def update_job_application(self, id, data: ApplicationUpdate, user: User):
        if data.status == ApplicationStatus.DELETED:
            raise InvalidApplicationStatus()

        application = await self._get_application_by_id_or_raise(id, user.id)
        await self._check_curriculum_owner(data.curriculum_id, user.id)

        previous_status = application.status
        update_fields = data.model_dump(exclude_unset=True).items()
        for field, value in update_fields:
            setattr(application, field, value)

        await self.repo.update(application)
        # Saving the same status (or only other fields) adds nothing to the history
        if application.status != previous_status:
            await self.repo.add_status_change(application)

    async def delete_job_application(self, id, user: User):
        application = await self._get_application_by_id_or_raise(id, user.id)
        application.status = ApplicationStatus.DELETED
        await self.repo.update(application)

    async def detail_job_application(self, id, user: User):
        application = await self._get_application_by_id_or_raise(id, user.id)
        return ApplicationDetail.model_validate(application).model_dump()

    async def get_status_history(self, id, user: User) -> list[ApplicationStatusChangeDetail]:
        await self._get_application_by_id_or_raise(id, user.id)
        history = await self.repo.get_status_history(id)
        return [ApplicationStatusChangeDetail.model_validate(change) for change in history]

    async def get_all_job_applications(
        self, user: User, filters: ApplicationFilters
    ) -> Page[ApplicationDetail]:
        applications, total = await self.repo.get_all_from_user(
            user.id,
            filters.limit,
            filters.offset,
            filters.q,
            filters.status,
            filters.priority,
            filters.sort,
        )
        return Page[ApplicationDetail](
            items=[ApplicationDetail.model_validate(application) for application in applications],
            total=total,
            limit=filters.limit,
            offset=filters.offset,
        )

    async def export_job_applications(self, user: User, filters: ApplicationExportFilters) -> bytes:
        applications, _ = await self.repo.get_all_from_user(
            user.id, None, 0, filters.q, filters.status, filters.priority, filters.sort
        )
        curriculums = await self.curriculum_repo.get_all_from_user(user.id)
        cv_names = {curriculum.id: curriculum.name for curriculum in curriculums}
        tz = timezone(-timedelta(minutes=filters.tz_offset))
        return build_applications_xlsx(applications, cv_names, tz)

    async def count_all_status_job_applications(self, user: User) -> dict[ApplicationStatus, int]:
        postulations = await self.repo.count_all_status_from_user(user.id)
        return dict(postulations)
