from uuid import UUID

from fastapi import APIRouter
from tracker.auth.dependencies import CurrentUser
from tracker.interviews.dependencies import InterviewsServiceDep
from tracker.interviews.schema import (
    InterviewCreate,
    InterviewDetail,
    InterviewUpdate,
    InterviewWithApplication,
)

router = APIRouter(prefix="/interviews/api/v1", tags=["Interviews"])


@router.post("/", status_code=201)
async def create_interview(data: InterviewCreate, user: CurrentUser, service: InterviewsServiceDep):
    await service.create_interview(data, user)
    return {"msg": "Interview created"}


# Every interview of the user, oldest first, with its postulation's position and company
@router.get("/", status_code=200, response_model=list[InterviewWithApplication])
async def get_interviews(user: CurrentUser, service: InterviewsServiceDep):
    return await service.get_user_interviews(user)


# Oldest first, so the front can draw them as a timeline
@router.get("/application/{application_id}", status_code=200, response_model=list[InterviewDetail])
async def get_application_interviews(
    application_id: UUID, user: CurrentUser, service: InterviewsServiceDep
):
    return await service.get_application_interviews(application_id, user)


@router.get("/{id}", status_code=200)
async def detail_interview(id: UUID, user: CurrentUser, service: InterviewsServiceDep):
    interview = await service.detail_interview(id, user)
    return {"interview": interview}


@router.patch("/{id}", status_code=200)
async def update_interview(
    id: UUID, data: InterviewUpdate, user: CurrentUser, service: InterviewsServiceDep
):
    await service.update_interview(id, data, user)
    return {"msg": "Interview updated"}


@router.delete("/{id}", status_code=200)
async def delete_interview(id: UUID, user: CurrentUser, service: InterviewsServiceDep):
    await service.delete_interview(id, user)
    return {"msg": "Interview deleted"}
