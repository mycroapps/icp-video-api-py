from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, HttpUrl

from .models import JobStatus


class SetInputRequest(BaseModel):
    url: HttpUrl


class JobResponse(BaseModel):
    job_id: str
    status: JobStatus

    class Config:
        orm_mode = True


class RunJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    message: str


class JobResultResponse(BaseModel):
    job_id: str
    status: JobStatus
    result: Optional[dict]
    error: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True
