from uuid import UUID
from typing import Annotated

from fastapi import APIRouter, Form, UploadFile
from tracker.auth.dependencies import CurrentUser
from tracker.curriculums.dependencies import CurriculumsServiceDep

router = APIRouter(prefix="/curriculums/api/v1", tags=["Curriculums"])


@router.post("/", status_code=201)
async def upload_curriculum(
    file: UploadFile,
    name: Annotated[str, Form(max_length=200)],
    user: CurrentUser,
    service: CurriculumsServiceDep,
):
    curriculum_id = await service.upload_curriculum(user, file, name)
    return {"id": curriculum_id}


@router.get("/{id}/download", status_code=200)
async def download_curriculum(id: UUID, user: CurrentUser, service: CurriculumsServiceDep):
    url = await service.get_download_url(id, user)
    return {"url": url}


@router.delete("/{id}", status_code=200)
async def delete_curriculum(id: UUID, user: CurrentUser, service: CurriculumsServiceDep):
    await service.delete_curriculum(id, user)
    return {"msg": "Curriculum deleted"}