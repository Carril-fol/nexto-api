from uuid import UUID, uuid4

from fastapi import UploadFile
from tracker.curriculums.exceptions import (
    CurriculumAccessDenied,
    CurriculumNotExists,
    InvalidCurriculumFile,
)
from tracker.curriculums.models import Curriculum
from tracker.curriculums.repository import CurriculumsRepository
from tracker.curriculums.schema import CurriculumDetail
from tracker.shared.infrastructure.storage import delete_file, get_file_url, upload_file
from tracker.users.models import User

MAX_SIZE = 5 * 1024 * 1024


class CurriculumsService:
    def __init__(self, curriculum_repository: CurriculumsRepository):
        self.repo = curriculum_repository

    async def _get_curriculum_by_id_or_raise(self, id, user_id):
        curriculum = await self.repo.get_by_id(id)
        if not curriculum:
            raise CurriculumNotExists()
        if curriculum.user_id != user_id:
            raise CurriculumAccessDenied()
        return curriculum

    async def get_all_curriculums(self, user: User) -> list[CurriculumDetail]:
        # shortcut: no pagination, a user keeps a handful of CVs; add Page/PageParams if that grows
        curriculums = await self.repo.get_all_from_user(user.id)
        return [CurriculumDetail.model_validate(curriculum) for curriculum in curriculums]

    async def get_download_url(self, id, user: User) -> str:
        curriculum = await self._get_curriculum_by_id_or_raise(id, user.id)
        return get_file_url(curriculum.file_key, filename=f"{curriculum.name}.pdf")

    async def upload_curriculum(self, user: User, file: UploadFile, name: str) -> UUID:
        if file.content_type != "application/pdf":
            raise InvalidCurriculumFile("Invalid file type. Only PDF files are allowed.")

        body = await file.read(MAX_SIZE + 1)
        if len(body) > MAX_SIZE:
            raise InvalidCurriculumFile("File too large. Maximum size is 5 MB.")

        if not body.startswith(b"%PDF"):
            raise InvalidCurriculumFile("Invalid PDF file.")

        curriculum_id = uuid4()
        key = f"{user.id}/{curriculum_id}.pdf"

        await upload_file(key, body, file.content_type)
        try:
            await self.repo.create(
                Curriculum(id=curriculum_id, file_key=key, name=name, user_id=user.id)
            )
        except Exception:
            await delete_file(key)
            raise
        return curriculum_id

    async def delete_curriculum(self, id, user: User):
        curriculum = await self._get_curriculum_by_id_or_raise(id, user.id)
        await self.repo.delete(curriculum.id)
        await delete_file(curriculum.file_key)
