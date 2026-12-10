from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_serializer
from tracker.applications.models import (
    ApplicationModality,
    ApplicationPriority,
    ApplicationSort,
    ApplicationStatus,
)
from tracker.shared.base.schema import PageParams

DESCRIPTION_MAX_LENGTH = 5000


class ApplicationBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    position: str = Field(min_length=1, max_length=200)
    company: str | None = Field(default=None, max_length=200)
    link: HttpUrl
    description: str = Field(default="", max_length=DESCRIPTION_MAX_LENGTH)
    curriculum_id: UUID | None = None
    salary: str | None = Field(default=None, max_length=100)
    modality: ApplicationModality | None = None
    source: str | None = Field(default=None, max_length=100)
    recruiter: str | None = Field(default=None, max_length=200)
    priority: ApplicationPriority | None = None

    @field_serializer("link")
    def serialize_link(self, link: HttpUrl):
        return str(link)


class ApplicationCreate(ApplicationBase):
    model_config = ConfigDict(from_attributes=True)


class ApplicationUpdate(ApplicationBase):
    model_config = ConfigDict(from_attributes=True)
    position: str = Field(default=None, min_length=1, max_length=200)
    company: str | None = Field(default=None, max_length=200)
    link: HttpUrl = None
    description: str = Field(default=None, max_length=DESCRIPTION_MAX_LENGTH)
    curriculum_id: UUID | None = None
    salary: str | None = Field(default=None, max_length=100)
    modality: ApplicationModality | None = None
    source: str | None = Field(default=None, max_length=100)
    recruiter: str | None = Field(default=None, max_length=200)
    priority: ApplicationPriority | None = None
    status: ApplicationStatus = None


class ApplicationStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ApplicationStatus


class ApplicationDetail(ApplicationBase):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    status: ApplicationStatus
    created_at: datetime
    updated_at: datetime


class ApplicationStatusChangeDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    status: ApplicationStatus
    changed_at: datetime


class ApplicationQuery(BaseModel):
    q: str | None = Field(None, max_length=200, description="Search in position and company.")
    status: ApplicationStatus | None = None
    priority: ApplicationPriority | None = None
    sort: ApplicationSort = ApplicationSort.NEWEST


# One model per endpoint because FastAPI only expands a query model when it is the endpoint's
# only query param.
class ApplicationFilters(PageParams, ApplicationQuery):
    """List query params."""


class ApplicationExportFilters(ApplicationQuery):
    """Export query params."""

    tz_offset: int = Field(
        0,
        ge=-840,
        le=840,
        description="Minutes behind UTC, as JS getTimezoneOffset() (180 in Argentina).",
    )
