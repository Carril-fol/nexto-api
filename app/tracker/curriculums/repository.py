from sqlalchemy.ext.asyncio import AsyncSession
from tracker.curriculums.models import Curriculum
from tracker.shared.base.repository import BaseRepository

class CurriculumsRepository(BaseRepository[Curriculum]):
    def __init__(self, db: AsyncSession):
        super().__init__(Curriculum, db)