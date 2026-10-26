from tracker.shared.base.schema import PageParams, Page

from tracker.users.models import User

from tracker.applications.repository import ApplicationsRepository
from tracker.applications.schema import ApplicationCreate, ApplicationUpdate, ApplicationDetail
from tracker.applications.models import Application, ApplicationStatus
from tracker.applications.exceptions import ApplicationNotExists, ApplicationAlreadyHasThatStatus, ApplicationAccessDenied

class ApplicationsService:

    def __init__(self, application_repo: ApplicationsRepository):
        self.repo = application_repo

    async def _get_application_by_id_or_raise(self, id, user_id):
        application = await self.repo.get_by_id(id)
        if not application:
            raise ApplicationNotExists()
        
        if application.user_id != user_id:
            raise ApplicationAccessDenied()
        return application

    async def create_job_application(self, data: ApplicationCreate, user: User):
        application = Application(user_id=user.id, **data.model_dump())
        await self.repo.create(application)

    async def update_job_application(self, id, data: ApplicationUpdate, user: User):
        application = await self._get_application_by_id_or_raise(id, user.id)

        if application.status == ApplicationStatus.DELETED:
            raise ApplicationNotExists()

        update_fields = data.model_dump().items()
        for field, value in update_fields:
            setattr(application, field, value)

        await self.repo.update(application)

    async def delete_job_application(self, id, data: dict, user: User):
        application = await self._get_application_by_id_or_raise(id, user.id)

        if application.status == ApplicationStatus.DELETED:
            raise ApplicationAlreadyHasThatStatus()

        update_fields = data.items()
        for field, value in update_fields:
            setattr(application, field, value)

        await self.repo.update(application)

    async def detail_job_application(self, id, user: User):
        application = await self._get_application_by_id_or_raise(id, user.id)
        return ApplicationDetail.model_validate(application).model_dump()

    async def get_all_job_applications(self, user: User, page: PageParams) -> Page[ApplicationDetail]:
        applications, total = await self.repo.get_all_from_user(user.id, page.limit, page.offset)
        return Page[ApplicationDetail](
            items=[ApplicationDetail.model_validate(application) for application in applications],
            total=total,
            limit=page.limit,
            offset=page.offset,
        )