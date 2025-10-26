# VideoAI FastAPI Wrapper

This project exposes a lightweight REST API around the `inference.py` entry point of the VideoAI pipeline.  It orchestrates job submission, asynchronous execution, and result tracking in PostgreSQL while delegating the heavy lifting to the upstream VideoLLaMA2 inference script.

## Requirements

- Python 3.10+
- PostgreSQL database (configure via `DATABASE_URL`)
- VideoAI environment containing `inference.py` and associated model assets (configure via `VIDEO_AI_ROOT`, `VIDEO_AI_MODEL_PATH`, `VIDEO_AI_LORA_PATH`)
- FFmpeg (`ffprobe`) available on the system `PATH`

Install dependencies:

```bash
pip install -r requirements.txt
```

## Configuration

Environment variables control runtime behaviour:

| Variable | Default | Description |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql+psycopg://postgres:postgres@localhost:5432/videoai` | SQLAlchemy connection string for PostgreSQL |
| `VIDEO_AI_ROOT` | `/VideoLLaMA2` | Directory containing `inference.py` |
| `VIDEO_AI_MODEL_PATH` | `DAMO-NLP-SG/VideoLLaMA2.1-7B-AV` | Model identifier passed to `inference.py` |
| `VIDEO_AI_LORA_PATH` | `ella0106/icp-video` | LoRA adapter identifier |
| `PYTHON_EXECUTABLE` | `python` | Python interpreter used to invoke the inference script |
| `VIDEO_AI_WORKSPACE_ROOT` | `./data/jobs` | Directory for temporary job artifacts |
| `VIDEO_AI_REQUEST_TIMEOUT` | `1800` | Subprocess timeout (seconds) |
| `VIDEO_AI_DOWNLOAD_CHUNK_SIZE` | `1048576` | Streaming download chunk size (bytes) |

Optionally place these values in a `.env` file at the project root.

## Database migrations

On application startup the ORM will automatically create the `jobs` table if it does not yet exist.  For production environments consider using a migration tool such as Alembic.

## Running the API

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## API Endpoints

### `POST /set_input_file`

Register a new VideoAI job.

Request body:

```json
{
  "url": "https://example.com/path/to/video.mp4"
}
```

Response:

```json
{
  "job_id": "<uuid>",
  "status": "pending"
}
```

### `GET /run`

Trigger execution for a queued job. The heavy inference is executed in a FastAPI background task so the endpoint returns immediately.

Query parameters:

- `job_id`: identifier returned from `/set_input_file`

Response:

```json
{
  "job_id": "<uuid>",
  "status": "pending",
  "message": "Job scheduled"
}
```

### `GET /get_result`

Fetch the persisted status and result payload for a job.

Query parameters:

- `job_id`: identifier returned from `/set_input_file`

Response:

```json
{
  "job_id": "<uuid>",
  "status": "finished",
  "result": {
    "<uuid>": "mm:ss → mm:ss — description"
  },
  "error": null,
  "created_at": "2024-01-01T12:00:00",
  "updated_at": "2024-01-01T12:05:00"
}
```

If inference fails the response will contain `status: "error"` and an error description.

## Execution flow

1. `/set_input_file` persists a job record with `pending` status.
2. `/run` streams the video asset, computes its duration via `ffprobe`, prepares the JSON payload expected by `inference.py`, and launches the upstream script as a subprocess.
3. The inference output is parsed and stored in the database. Temporary artifacts are removed once processing succeeds (or fails).

## Development notes

- The service expects the VideoAI environment (weights, tokenizer, etc.) to be pre-installed and accessible to the configured Python interpreter.
- Ensure the process has read/write permissions to the workspace directory and database.
- Network access is required for downloading the video assets supplied via URL.
