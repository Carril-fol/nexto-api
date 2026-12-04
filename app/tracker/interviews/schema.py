from datetime import datetime
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict
from tracker.interviews.models import InterviewStatus


class InterviewCreate(BaseModel):
    application_id: UUID
    # Aware: a date without a timezone would be read in the server's zone, not the user's
    scheduled_at: AwareDatetime
    status: InterviewStatus = InterviewStatus.SCHEDULED


class InterviewUpdate(BaseModel):
    scheduled_at: AwareDatetime | None = None
    status: InterviewStatus | None = None


class InterviewDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    application_id: UUID
    status: InterviewStatus
    scheduled_at: datetime
    created_at: datetime
    updated_at: datetime


class InterviewWithApplication(InterviewDetail):
    """For the interviews page: which postulation each one belongs to."""

    position: str
    company: str | None
