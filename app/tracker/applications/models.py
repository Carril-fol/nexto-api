from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column
from tracker.shared.core.database import Base


class ApplicationStatus(StrEnum):
    APPLIED = "applied"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    DELETED = "deleted"


class ApplicationModality(StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"


class ApplicationSort(StrEnum):
    NEWEST = "newest"
    OLDEST = "oldest"
    UPDATED = "updated"
    COMPANY = "company"
    STATUS = "status"
    PRIORITY = "priority"


class ApplicationPriority(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    FAVORITE = "favorite"


class Application(Base):
    __tablename__ = "applications"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    position: Mapped[str] = mapped_column(String(200))
    company: Mapped[str | None] = mapped_column(String(200), default=None)
    link: Mapped[str] = mapped_column(String(2000))
    description: Mapped[str] = mapped_column(Text, default="")
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", name="fk_applications_user_id_users", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    curriculum_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "curriculums.id", name="fk_applications_curriculum_id_curriculums", ondelete="SET NULL"
        ),
        default=None,
        index=True,
    )
    status: Mapped[ApplicationStatus] = mapped_column(
        Enum(ApplicationStatus, native_enum=False, length=20),
        default=ApplicationStatus.APPLIED,
    )
    salary: Mapped[str | None] = mapped_column(String(100), default=None)
    modality: Mapped[ApplicationModality | None] = mapped_column(
        Enum(ApplicationModality, native_enum=False, length=20), default=None
    )
    source: Mapped[str | None] = mapped_column(String(100), default=None)
    recruiter: Mapped[str | None] = mapped_column(String(200), default=None)
    priority: Mapped[ApplicationPriority | None] = mapped_column(
        Enum(ApplicationPriority, native_enum=False, length=20), default=None
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ApplicationStatusChange(Base):
    """One row per status an application went through, oldest first."""

    __tablename__ = "application_status_changes"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    application_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "applications.id",
            name="fk_application_status_changes_application_id_applications",
            ondelete="CASCADE",
        ),
        index=True,
    )
    status: Mapped[ApplicationStatus] = mapped_column(
        Enum(ApplicationStatus, native_enum=False, length=20)
    )
    # Set in Python: microseconds keep the order when two changes land in the same second
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), server_default=func.now()
    )
