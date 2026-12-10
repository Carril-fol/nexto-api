from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response
from tracker.applications.dependencies import ApplicationsServiceDep
from tracker.applications.models import ApplicationStatus
from tracker.applications.schema import (
    ApplicationCreate,
    ApplicationDetail,
    ApplicationExportFilters,
    ApplicationFilters,
    ApplicationStatusChangeDetail,
    ApplicationUpdate,
)
from tracker.auth.dependencies import CurrentUser
from tracker.shared.base.schema import Page

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

router = APIRouter(prefix="/applications/api/v1", tags=["Applications"], dependencies=[])


@router.post("/", status_code=201)
async def create_application(
    data: ApplicationCreate, user: CurrentUser, service: ApplicationsServiceDep
):
    await service.create_job_application(data, user)
    return {"msg": "Job application created"}


@router.patch("/{id}", status_code=200)
async def update_application(
    id: UUID, data: ApplicationUpdate, user: CurrentUser, service: ApplicationsServiceDep
):
    await service.update_job_application(id, data, user)
    return {"msg": "Job application updated"}


@router.delete("/{id}", status_code=200)
async def delete_application(id: UUID, user: CurrentUser, service: ApplicationsServiceDep):
    await service.delete_job_application(id, user)
    return {"msg": "Job application deleted"}


@router.get("/count", status_code=200, response_model=dict[ApplicationStatus, int])
async def count_applications(user: CurrentUser, service: ApplicationsServiceDep):
    return await service.count_all_status_job_applications(user)


@router.get(
    "/export",
    status_code=200,
    response_class=Response,
    responses={200: {"content": {XLSX: {}}, "description": "Excel file with the applications."}},
)
async def export_applications(
    filters: Annotated[ApplicationExportFilters, Query()],
    user: CurrentUser,
    service: ApplicationsServiceDep,
):
    content = await service.export_job_applications(user, filters)
    return Response(
        content,
        media_type=XLSX,
        headers={"Content-Disposition": 'attachment; filename="postulaciones.xlsx"'},
    )


@router.get("/{id}/history", status_code=200, response_model=list[ApplicationStatusChangeDetail])
async def application_history(id: UUID, user: CurrentUser, service: ApplicationsServiceDep):
    return await service.get_status_history(id, user)


@router.get("/{id}", status_code=200)
async def detail_application(id: UUID, user: CurrentUser, service: ApplicationsServiceDep):
    application = await service.detail_job_application(id, user)
    return {"application": application}


@router.get("/", response_model=Page[ApplicationDetail], status_code=200)
async def get_applications(
    filters: Annotated[ApplicationFilters, Query()],
    user: CurrentUser,
    service: ApplicationsServiceDep,
):
    return await service.get_all_job_applications(user, filters)
