from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.config import get_settings
from api.db.session import init_db
from api.video_events.routing import router as video_events_router
from api.watch_sessions.routing import router as watch_sessions_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title="YouTube Video Analytics API",
        summary="Collects YouTube watch sessions and time-series video engagement events.",
        version="1.0.0",
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Referer", "X-Session-Id"],
    )

    application.include_router(
        video_events_router, prefix="/api/video-events", tags=["video-events"]
    )
    application.include_router(
        watch_sessions_router, prefix="/api/watch-sessions", tags=["watch-sessions"]
    )

    @application.get("/", tags=["system"])
    def read_root():
        return {
            "name": "YouTube Video Analytics API",
            "status": "ok",
            "docs": "/docs",
        }

    @application.get("/healthz", tags=["system"])
    def read_api_health():
        return {"status": "ok"}

    return application


app = create_app()
