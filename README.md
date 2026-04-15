# YouTube Video Analytics API

A production-minded FastAPI service for collecting YouTube player events, grouping them into watch sessions, and querying engagement metrics from TimescaleDB.

The API is designed for a web client that embeds YouTube videos and posts player state changes such as `CUED`, `PLAYING`, `PAUSED`, and progress updates. Events are stored as time-series rows so analytics can be queried by time bucket and video ID.

## Contents

| Section | Purpose |
| --- | --- |
| [Features](#features) | What the service does |
| [Architecture](#architecture) | Runtime components and request flow |
| [Project Layout](#project-layout) | Where code lives |
| [Configuration](#configuration) | Required and optional environment variables |
| [Quick Start](#quick-start) | Docker Compose workflow |
| [API Usage](#api-usage) | Request and response examples |
| [Development](#development) | Local commands, tests, linting, and conventions |
| [Troubleshooting](#troubleshooting) | Common setup and runtime issues |

## Features

- Creates anonymous watch sessions with a generated `watch_session_id`.
- Accepts YouTube player state events and optionally associates them with a session using `X-Session-Id`.
- Stores events in TimescaleDB hypertables through SQLModel-compatible models.
- Updates `last_active` for known sessions when new events arrive.
- Provides bucketed analytics endpoints for top videos and a single video.
- Validates payload size, numeric ranges, analytics time windows, and Timescale bucket intervals.
- Uses explicit database error handling with rollback on failed writes.
- Exposes `/healthz` and generated OpenAPI docs at `/docs`.

## Architecture

```mermaid
flowchart LR
    Browser["Browser / Next.js YouTube embed"] -->|"POST /api/watch-sessions"| API["FastAPI app"]
    Browser -->|"POST /api/video-events<br/>X-Session-Id"| API
    API --> Routes["Route handlers"]
    Routes --> Models["SQLModel / Timescale models"]
    Models --> DB[("TimescaleDB<br/>PostgreSQL")]
    API -->|"GET /api/video-events/top"| Analytics["Bucketed analytics queries"]
    Analytics --> DB
```

### Execution Flow

1. `main.py` creates the FastAPI application, configures CORS, registers routers, and initializes database metadata during startup.
2. `api/config.py` reads environment variables and derives allowed CORS origins.
3. `api/db/session.py` lazily creates the database engine and provides request-scoped SQLModel sessions.
4. `api/watch_sessions/routing.py` creates watch sessions and records `Referer`.
5. `api/video_events/routing.py` stores player events, updates known session activity, and serves aggregate analytics.
6. `api/analytics.py` validates bucket intervals and time-window parameters before queries reach TimescaleDB.

## Project Layout

```text
.
├── boot/docker-run.sh              # Production container entrypoint
├── compose.yaml                    # FastAPI + TimescaleDB development stack
├── Dockerfile.web                  # API container image
├── requirements.txt                # Runtime Python dependencies
├── requirements-dev.txt            # Test/lint dependencies
├── pyproject.toml                  # Pytest and Ruff configuration
├── src
│   ├── main.py                     # FastAPI app factory and system endpoints
│   └── api
│       ├── analytics.py            # Analytics query validation helpers
│       ├── config.py               # Environment configuration
│       ├── db/session.py           # SQLModel engine/session lifecycle
│       ├── utils.py                # Small shared helpers
│       ├── video_events            # Event models and routes
│       └── watch_sessions          # Session models and routes
└── tests                           # Unit/API tests
```

## Configuration

| Variable | Required | Example | Description |
| --- | --- | --- | --- |
| `DATABASE_URL` | Yes | `postgresql+psycopg://time-user:time-pw@db_service:5432/timescaledb` | SQLAlchemy URL for PostgreSQL/TimescaleDB. Required when the app starts and initializes metadata. |
| `HOST` | No | `localhost` | Browser-facing frontend host used to derive CORS origins. |
| `HOST_SCHEME` | No | `http` | Scheme used with `HOST`; defaults to `http`. |
| `HOST_PORT` | No | `3000` | Optional frontend port used to derive `scheme://host:port`. |
| `CORS_ORIGINS` | No | `https://app.example.com,https://admin.example.com` | Comma-separated explicit CORS origins. |
| `PORT` | No | `8002` | Runtime port used by `boot/docker-run.sh`; defaults to `8000`. |

The Compose workflow loads `.env.compose`, which is suitable for local Docker development.

## Quick Start

### Prerequisites

- Docker with Docker Compose.
- Python 3.11+ for local tests and tooling.

### Run With Docker Compose

```bash
docker compose up --build
```

Compose starts:

| Service | URL / Port | Purpose |
| --- | --- | --- |
| `app` | `http://localhost:8002` | FastAPI application |
| `db_service` | `localhost:5432` | TimescaleDB database |

Open:

- API docs: `http://localhost:8002/docs`
- Health check: `http://localhost:8002/healthz`

### Stop Services

```bash
docker compose down
```

To remove the local database volume as well:

```bash
docker compose down -v
```

## API Usage

### Create A Watch Session

```bash
curl -X POST http://localhost:8002/api/watch-sessions/ \
  -H "Content-Type: application/json" \
  -H "Referer: https://example.com/watch" \
  -d '{
    "path": "/courses/intro-to-video",
    "video_id": "abc123"
  }'
```

Example response:

```json
{
  "id": 1,
  "time": "2026-04-14T10:15:30Z",
  "watch_session_id": "2c7a63e0-9df0-4186-b8a1-0a7e9be65a77",
  "path": "/courses/intro-to-video",
  "referer": "https://example.com/watch",
  "video_id": "abc123",
  "last_active": "2026-04-14T10:15:30Z"
}
```

### Create A Video Event

```bash
curl -X POST http://localhost:8002/api/video-events/ \
  -H "Content-Type: application/json" \
  -H "X-Session-Id: 2c7a63e0-9df0-4186-b8a1-0a7e9be65a77" \
  -H "Referer: https://example.com/watch" \
  -d '{
    "is_ready": true,
    "video_id": "abc123",
    "video_title": "Demo Video",
    "current_time": 42.5,
    "video_state_label": "PLAYING",
    "video_state_value": 1
  }'
```

Example response:

```json
{
  "id": 10,
  "video_id": "abc123",
  "current_time": 42.5,
  "time": "2026-04-14T10:16:05Z",
  "watch_session_id": "2c7a63e0-9df0-4186-b8a1-0a7e9be65a77"
}
```

### Query Top Videos

```bash
curl "http://localhost:8002/api/video-events/top?bucket=1%20day&hours-ago=72&hours-until=0"
```

### Query One Video

```bash
curl "http://localhost:8002/api/video-events/abc123?bucket=1%20hour&hours-ago=24&hours-until=0"
```

Analytics responses contain:

| Field | Meaning |
| --- | --- |
| `time` | Start time of the TimescaleDB bucket |
| `video_id` | YouTube video ID |
| `total_events` | Number of non-`CUED` events in the bucket |
| `max_viewership` | Highest reported `current_time` in seconds |
| `avg_viewership` | Average reported `current_time` in seconds |
| `unique_views` | Count of distinct `watch_session_id` values |

Valid bucket examples: `15 minutes`, `1 hour`, `1 day`, `1 week`, `1 month`.

## Development

### Local Environment

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements-dev.txt
```

Run the API locally against a reachable TimescaleDB:

```bash
export DATABASE_URL="postgresql+psycopg://time-user:time-pw@localhost:5432/timescaledb"
export CORS_ORIGINS="http://localhost:3000"
uvicorn src.main:app --reload --port 8002
```

When running from `src` as the working directory, use `uvicorn main:app --reload --port 8002`.

### Test And Lint

```bash
pytest
ruff check .
```

### Docker Validation

```bash
docker compose up --build
curl http://localhost:8002/healthz
```

The application initializes database metadata during startup. If `DATABASE_URL` is missing or TimescaleDB is unavailable, startup should fail loudly rather than accepting writes that cannot be persisted.

## Data Model

### WatchSession

Stores a generated session ID, request context, video ID, and `last_active`. Sessions are retained for three years by the Timescale model configuration.

### YouTubeWatchEvent

Stores raw player state, video metadata, current playback time, optional session ID, and request referer. Events are retained for one year and configured for Timescale compression by `video_id`.

## Reliability And Security Notes

- CORS origins are derived from explicit non-empty values only.
- Request payloads and headers have length bounds.
- Analytics bucket intervals use an allow-list pattern instead of passing arbitrary strings through unchecked.
- Database writes roll back on SQLAlchemy failures and return `503`.
- Analytics query failures return a bounded `400` response while logging server-side details.
- The API does not authenticate clients. Deploy it behind an authenticated frontend, API gateway, or trusted network if events should not be publicly writable.

## Troubleshooting

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| `DATABASE_URL is required` | Environment was not loaded | Set `DATABASE_URL` or use `docker compose up --build`. |
| App cannot connect to database in Docker | DB is still starting or credentials changed | Check `docker compose logs db_service`; Compose includes a healthcheck before app startup. |
| Browser CORS failure | Frontend origin not configured | Set `CORS_ORIGINS` or `HOST`, `HOST_SCHEME`, and `HOST_PORT`. |
| `422` on analytics bucket | Unsupported interval format | Use values such as `1 day`, `15 minutes`, or `1 hour`. |
| `422` on time window | `hours-until` is greater than or equal to `hours-ago` | Make `hours-ago` larger than `hours-until`. |
| `503 Database write failed` | Insert/update failed | Check app logs and database connectivity. |

## Production Checklist

- Set an explicit `DATABASE_URL` secret outside source control.
- Set exact `CORS_ORIGINS` for deployed frontend domains.
- Put the API behind TLS and an authentication or rate-limiting boundary.
- Run migrations/schema initialization as part of deployment startup.
- Monitor write latency, DB connection errors, and event ingestion volume.
- Add dashboard-level queries or materialized aggregates if analytics volume grows beyond ad hoc query needs.
