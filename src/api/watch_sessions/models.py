import uuid
from datetime import datetime

from sqlmodel import Field, SQLModel
from timescaledb import TimescaleModel
from timescaledb.utils import get_utc_now


def generate_session_id() -> str:
    return str(uuid.uuid4())


class WatchSession(TimescaleModel, table=True):
    watch_session_id: str = Field(default_factory=generate_session_id, index=True)
    path: str = Field(default="", max_length=2048, index=True)
    referer: str = Field(default="", max_length=2048, index=True)
    video_id: str = Field(default="", max_length=128, index=True)
    last_active: datetime = Field(default_factory=get_utc_now)

    __chunk_time_interval__ = "INTERVAL 30 days"
    __drop_after__ = "INTERVAL 3 years"


class WatchSessionCreate(SQLModel, table=False):
    path: str = Field(default="", max_length=2048)
    video_id: str = Field(default="", max_length=128)
