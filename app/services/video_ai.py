from __future__ import annotations

import json
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional

import requests

from ..config import settings
from ..crud import persist_job_paths, save_job_result, update_job_status
from ..db import SessionLocal
from ..models import Job, JobStatus

LOGGER = logging.getLogger(__name__)


class VideoAIError(Exception):
    """Custom error raised when VideoAI inference fails."""


def _download_video(url: str, destination: Path) -> Path:
    response = requests.get(url, stream=True, timeout=60)
    response.raise_for_status()

    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as file_handle:
        for chunk in response.iter_content(chunk_size=settings.download_chunk_size):
            if chunk:
                file_handle.write(chunk)
    return destination


def _get_video_duration(video_path: Path) -> Optional[str]:
    ffprobe_cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(video_path),
    ]
    try:
        completed = subprocess.run(
            ffprobe_cmd,
            capture_output=True,
            text=True,
            check=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        LOGGER.warning("Unable to compute video duration for %s: %s", video_path, exc)
        return None

    try:
        seconds = float(completed.stdout.strip())
    except ValueError:
        LOGGER.warning("Received non-numeric duration output for %s: %s", video_path, completed.stdout)
        return None

    minutes, remaining_seconds = divmod(int(seconds), 60)
    return f"{minutes:02d}:{remaining_seconds:02d}"


def _write_test_json(job: Job, video_path: Path, duration: Optional[str], target_dir: Path) -> Path:
    duration_string = duration or "00:00"
    test_payload = [
        {
            "video_id": job.id,
            "duration_string": duration_string,
            "video_path": str(video_path),
        }
    ]
    target_dir.mkdir(parents=True, exist_ok=True)
    test_path = target_dir / "input.json"
    with test_path.open("w", encoding="utf-8") as fp:
        json.dump(test_payload, fp, ensure_ascii=False, indent=2)
    return test_path


def _run_inference(test_json: Path, output_json: Path) -> None:
    inference_script = settings.video_ai_root / "inference.py"
    if not inference_script.exists():
        raise VideoAIError(f"Inference script not found at {inference_script}")

    command = [
        settings.python_executable,
        str(inference_script),
        "--model-path",
        settings.model_path,
        "--lora-path",
        settings.lora_path,
        "--test-json",
        str(test_json),
        "--output-name",
        str(output_json),
    ]
    LOGGER.info("Executing VideoAI command: %s", " ".join(command))
    try:
        subprocess.run(
            command,
            cwd=settings.video_ai_root,
            check=True,
            timeout=settings.request_timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise VideoAIError("VideoAI inference timed out") from exc
    except subprocess.CalledProcessError as exc:
        raise VideoAIError(f"VideoAI inference failed with exit code {exc.returncode}") from exc


def _parse_results(output_json: Path) -> Dict[str, Any]:
    if not output_json.exists():
        raise VideoAIError(f"Expected output file not found: {output_json}")

    with output_json.open("r", encoding="utf-8") as fp:
        data = json.load(fp)

    if isinstance(data, list) and data and isinstance(data[0], dict):
        return data[0]
    if isinstance(data, dict):
        return data

    raise VideoAIError("Unexpected output format returned by VideoAI")


def execute_job(job_id: str) -> None:
    LOGGER.info("Starting VideoAI job %s", job_id)
    with SessionLocal() as session:
        job = session.get(Job, job_id)
        if job is None:
            LOGGER.error("Job %s not found", job_id)
            return

        if job.status not in {JobStatus.pending, JobStatus.error}:
            LOGGER.info("Job %s is already in status %s", job_id, job.status)
            return

        update_job_status(session, job, JobStatus.running)

    workspace_dir = settings.workspace_root / job_id
    video_path = workspace_dir / "video.mp4"
    output_json = workspace_dir / "output.json"

    try:
        downloaded_path = _download_video(job.video_url, video_path)
        duration = _get_video_duration(downloaded_path)

        with SessionLocal() as session:
            job = session.get(Job, job_id)
            if job is None:
                LOGGER.error("Job %s disappeared after download", job_id)
                return
            persist_job_paths(
                session,
                job,
                video_path=str(downloaded_path),
                output_json_path=str(output_json),
                duration=duration,
            )

        test_json = _write_test_json(job, downloaded_path, duration, workspace_dir)
        with SessionLocal() as session:
            job = session.get(Job, job_id)
            if job is not None:
                persist_job_paths(session, job, test_json_path=str(test_json))

        _run_inference(test_json, output_json)
        results = _parse_results(output_json)

        with SessionLocal() as session:
            job = session.get(Job, job_id)
            if job is None:
                LOGGER.error("Job %s not found when saving results", job_id)
                return
            save_job_result(session, job, json.dumps(results, ensure_ascii=False))
        LOGGER.info("Job %s finished successfully", job_id)
    except Exception as exc:  # noqa: BLE001
        LOGGER.exception("Job %s failed: %s", job_id, exc)
        with SessionLocal() as session:
            job = session.get(Job, job_id)
            if job is not None:
                update_job_status(session, job, JobStatus.error, error=str(exc))
        if workspace_dir.exists():
            try:
                shutil.rmtree(workspace_dir)
            except OSError:
                LOGGER.warning("Failed to clean workspace for job %s", job_id)
    else:
        # clean up downloaded assets to conserve disk space
        if workspace_dir.exists():
            try:
                shutil.rmtree(workspace_dir)
            except OSError:
                LOGGER.warning("Failed to clean workspace for job %s", job_id)
