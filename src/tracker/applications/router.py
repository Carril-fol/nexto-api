from fastapi import APIRouter, Depends, Request

from tracker.shared.base.schema import Page, Pagination

from tracker.auth.dependencies import current_verified_user
from tracker.users.models import User

from tracker.applications.service import ApplicationsService
from tracker.applications.dependencies import get_applications_service
from tracker.applications.schema import ApplicationCreate, ApplicationUpdate, ApplicationStatusUpdate, ApplicationDetail
from tracker.applications.models import ApplicationStatus


router = APIRouter(
    prefix="/applications/api/v1",
    tags=["Applications"],
    dependencies=[]
)

@router.post("/", status_code=201)
async def create_application(
    request: Request,
    data: ApplicationCreate,
    user: User = Depends(current_verified_user),
    service: ApplicationsService = Depends(get_applications_service),
):
    await service.create_job_application(data, user)
    return {"msg": "Job application created"}, 201

@router.patch("/{id}", status_code=200)
async def update_application(
    id,
    request: Request,
    data: ApplicationUpdate,
    user: User = Depends(current_verified_user),
    service: ApplicationsService = Depends(get_applications_service),
):
    await service.update_job_application(id, data)
    return {"msg": "Job application updated"}, 200

@router.delete("/{id}", status_code=200)
async def delete_application(
    id,
    request: Request,
    user: User = Depends(current_verified_user),
    service: ApplicationsService = Depends(get_applications_service),
):
    data: ApplicationStatusUpdate = {"status": ApplicationStatus.DELETED }
    await service.update_job_application(id, data)
    return {"msg": "Job application updated"}, 200

@router.get("/{id}", status_code=200)
async def detail_application(
    id,
    request: Request,
    user: User = Depends(current_verified_user),
    service: ApplicationsService = Depends(get_applications_service),
):
    application = await service.detail_job_application(id, user)
    return {"application": application}, 200

@router.get("/", response_model=Page[ApplicationDetail], status_code=200)
async def get_applications(
    page: Pagination,
    user: User = Depends(current_verified_user),
    service: ApplicationsService = Depends(get_applications_service),
):
    return await service.get_all_job_applications(user, page)