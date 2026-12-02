from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class CurriculumDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str
    created_at: datetime
    updated_at: datetime
