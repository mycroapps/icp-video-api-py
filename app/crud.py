from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from .models import Job, JobStatus


def create_job(session: Session, video_url: str) -> Job:
    job = Job(video_url=video_url)
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def get_job(session: Session, job_id: str) -> Optional[Job]:
    return session.get(Job, job_id)


def update_job_status(session: Session, job: Job, status: JobStatus, *, error: str | None = None):
    job.mark_status(status)
    job.error_message = error
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def persist_job_paths(session: Session, job: Job, *, video_path: str | None = None, test_json_path: str | None = None, output_json_path: str | None = None, duration: str | None = None):
    if video_path is not None:
        job.local_video_path = video_path
    if test_json_path is not None:
        job.test_json_path = test_json_path
    if output_json_path is not None:
        job.output_json_path = output_json_path
    if duration is not None:
        job.duration = duration
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def save_job_result(session: Session, job: Job, result_json: str):
    job.result_json = result_json
    job.error_message = None
    job.mark_status(JobStatus.finished)
    session.add(job)
    session.commit()
    session.refresh(job)
    return job
