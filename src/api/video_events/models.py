from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict
from pydantic import Field as PydanticField
from sqlmodel import Field, SQLModel
from timescaledb import TimescaleModel


class YouTubeWatchEvent(TimescaleModel, table=True):
    is_ready: bool
    video_id: str = Field(max_length=128, index=True)
    video_title: str = Field(max_length=512)
    current_time: float = Field(ge=0)
    video_state_label: str = Field(max_length=64)
    video_state_value: int
    referer: str = Field(default="", max_length=2048, index=True)
    watch_session_id: Optional[str] = Field(default=None, max_length=128, index=True)

    __chunk_time_interval__ = "INTERVAL 7 days"
    __drop_after__ = "INTERVAL 1 year"
    __enable_compression__ = True
    __compress_orderby__ = "time DESC"
    __compress_segmentby__ = "video_id"
    __migrate_data__ = True
    __if_not_exists__ = True


class YouTubePlayerState(SQLModel, table=False):
    is_ready: bool
    video_id: str = Field(min_length=1, max_length=128)
    video_title: str = Field(default="", max_length=512)
    current_time: float = Field(ge=0)
    video_state_label: str = Field(min_length=1, max_length=64)
    video_state_value: int


class YouTubeWatchEventResponseModel(SQLModel, table=False):
    id: int = Field(primary_key=True)
    video_id: str
    current_time: float
    time: datetime
    watch_session_id: Optional[str] = None

class VideoStat(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    time: datetime
    video_id: str
    total_events: int = PydanticField(ge=0)
    max_viewership: Optional[float] = None
    avg_viewership: Optional[float] = None
    unique_views: int = PydanticField(default=0, ge=0)
