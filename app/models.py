from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, Enum, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class JobStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    finished = "finished"
    error = "error"


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    video_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    local_video_path: Mapped[Optional[str]] = mapped_column(String(4096), nullable=True)
    duration: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, native_enum=False, length=16), default=JobStatus.pending, nullable=False
    )
    result_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    test_json_path: Mapped[Optional[str]] = mapped_column(String(4096), nullable=True)
    output_json_path: Mapped[Optional[str]] = mapped_column(String(4096), nullable=True)

    def mark_status(self, status: JobStatus):
        self.status = status
        self.updated_at = datetime.now(timezone.utc)
