from __future__ import annotations

import json
import logging
from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query

from .config import settings
from .crud import create_job, get_job
from .db import Base, engine, get_session
from .models import JobStatus
from .schemas import JobResponse, JobResultResponse, RunJobResponse, SetInputRequest
from .services.video_ai import execute_job

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="VideoAI Wrapper API")


@app.on_event("startup")
def on_startup() -> None:
    settings.workspace_root.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)


@app.post("/set_input_file", response_model=JobResponse)
def set_input_file(
    payload: SetInputRequest,
    session=Depends(get_session),
):
    job = create_job(session, video_url=str(payload.url))
    return JobResponse(job_id=job.id, status=job.status)


@app.get("/run", response_model=RunJobResponse)
def run_job(
    background_tasks: BackgroundTasks,
    job_id: Annotated[str, Query(description="Identifier returned by /set_input_file")],
    session=Depends(get_session),
):
    job = get_job(session, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    if job.status == JobStatus.running:
        return RunJobResponse(job_id=job.id, status=job.status, message="Job is already running")
    if job.status == JobStatus.finished:
        return RunJobResponse(job_id=job.id, status=job.status, message="Job already finished")

    background_tasks.add_task(execute_job, job.id)
    return RunJobResponse(job_id=job.id, status=job.status, message="Job scheduled")


@app.get("/get_result", response_model=JobResultResponse)
def get_result(
    job_id: Annotated[str, Query(description="Identifier returned by /set_input_file")],
    session=Depends(get_session),
):
    job = get_job(session, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    result = None
    if job.result_json:
        try:
            result = json.loads(job.result_json)
        except json.JSONDecodeError:
            result = {"raw": job.result_json}

    return JobResultResponse(
        job_id=job.id,
        status=job.status,
        result=result,
        error=job.error_message,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )
