from __future__ import annotations

from pathlib import Path
from typing import Optional

from pydantic import BaseSettings, Field, validator


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    database_url: str = Field(
        "postgresql+psycopg://postgres:postgres@localhost:5432/videoai",
        alias="DATABASE_URL",
        description="SQLAlchemy connection string for the primary database.",
    )
    video_ai_root: Path = Field(
        Path("/VideoLLaMA2"),
        alias="VIDEO_AI_ROOT",
        description="Root directory that contains inference.py and model assets.",
    )
    model_path: str = Field(
        "DAMO-NLP-SG/VideoLLaMA2.1-7B-AV",
        alias="VIDEO_AI_MODEL_PATH",
        description="Model identifier passed to inference.py",
    )
    lora_path: str = Field(
        "ella0106/icp-video",
        alias="VIDEO_AI_LORA_PATH",
        description="LoRA adapter identifier passed to inference.py",
    )
    python_executable: str = Field(
        "python",
        alias="PYTHON_EXECUTABLE",
        description="Python interpreter used to launch inference.py",
    )
    workspace_root: Path = Field(
        Path("./data/jobs"),
        alias="VIDEO_AI_WORKSPACE_ROOT",
        description="Directory where temporary job assets (downloads, json files) are stored.",
    )
    request_timeout: int = Field(
        1800,
        alias="VIDEO_AI_REQUEST_TIMEOUT",
        description="Timeout in seconds for the inference subprocess.",
    )
    download_chunk_size: int = Field(
        1024 * 1024,
        alias="VIDEO_AI_DOWNLOAD_CHUNK_SIZE",
        description="Chunk size used when streaming video downloads.",
    )

    class Config:
        env_file = ".env"
        case_sensitive = False

    @validator("workspace_root", pre=True)
    def _expand_workspace_root(cls, value: Optional[str]) -> Path:
        if value is None:
            return Path("./data/jobs")
        return Path(value).expanduser().resolve()


settings = Settings()
