import logging

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, select
from timescaledb.hyperfunctions import time_bucket
from timescaledb.utils import get_utc_now

from api.analytics import (
    HoursAgoQuery,
    HoursUntilQuery,
    IntervalQuery,
    build_time_window,
    validate_bucket_interval,
)
from api.db.session import get_session
from api.utils import empty_to_none
from api.watch_sessions.models import WatchSession

from .models import (
    VideoStat,
    YouTubePlayerState,
    YouTubeWatchEvent,
    YouTubeWatchEventResponseModel,
)

router = APIRouter()
logger = logging.getLogger(__name__)


def _row_to_video_stat(row) -> VideoStat:
    return VideoStat(
        time=row[0],
        video_id=row[1],
        total_events=row[2],
        max_viewership=row[3],
        avg_viewership=row[4],
        unique_views=row[5] or 0,
    )


def _video_stats_query(bucket, start, end, video_id: str | None = None):
    unique_views = func.count(func.distinct(YouTubeWatchEvent.watch_session_id)).label(
        "unique_views"
    )
    query = (
        select(
            bucket,
            YouTubeWatchEvent.video_id,
            func.count().label("total_events"),
            func.max(YouTubeWatchEvent.current_time).label("max_viewership"),
            func.avg(YouTubeWatchEvent.current_time).label("avg_viewership"),
            unique_views,
        )
        .where(
            YouTubeWatchEvent.time > start,
            YouTubeWatchEvent.time <= end,
            YouTubeWatchEvent.video_state_label != "CUED",
        )
        .group_by(bucket, YouTubeWatchEvent.video_id)
    )

    if video_id is not None:
        query = query.where(YouTubeWatchEvent.video_id == video_id)

    return query


@router.post("/", response_model=YouTubeWatchEventResponseModel, status_code=201)
def create_video_event(
    payload: YouTubePlayerState,
    x_session_id: str | None = Header(default=None, alias="x-session-id", max_length=128),
    referer: str | None = Header(default=None, max_length=2048),
    db_session: Session = Depends(get_session),
):
    watch_session_id = empty_to_none(x_session_id)
    data = payload.model_dump()
    obj = YouTubeWatchEvent(**data)
    obj.referer = empty_to_none(referer) or ""
    obj.watch_session_id = watch_session_id

    try:
        if watch_session_id:
            watch_session_query = select(WatchSession).where(
                WatchSession.watch_session_id == watch_session_id
            )
            watch_session_obj = db_session.exec(watch_session_query).first()
            if watch_session_obj:
                watch_session_obj.last_active = get_utc_now()
                db_session.add(watch_session_obj)

        db_session.add(obj)
        db_session.commit()
        db_session.refresh(obj)
    except SQLAlchemyError as exc:
        db_session.rollback()
        logger.exception("Failed to create video watch event.")
        raise HTTPException(status_code=503, detail="Database write failed.") from exc

    return obj




@router.get("/top", response_model=list[VideoStat])
def get_top_video_stats(
    bucket: IntervalQuery = "1 day",
    hours_ago: HoursAgoQuery = 10,
    hours_until: HoursUntilQuery = 0,
    db_session: Session = Depends(get_session),
):
    start, end = build_time_window(hours_ago, hours_until)
    bucket_expression = time_bucket(validate_bucket_interval(bucket), YouTubeWatchEvent.time)
    query = _video_stats_query(bucket_expression, start, end).order_by(
        bucket_expression.desc(),
        func.count(func.distinct(YouTubeWatchEvent.watch_session_id)).desc(),
        YouTubeWatchEvent.video_id,
    )

    try:
        results = db_session.exec(query).fetchall()
    except SQLAlchemyError as exc:
        logger.warning("Top video stats query failed: %s", exc)
        raise HTTPException(
            status_code=400,
            detail="Invalid analytics query.",
        ) from exc

    return [_row_to_video_stat(row) for row in results]



@router.get("/{video_id}", response_model=list[VideoStat])
def get_video_stats(
    video_id: str,
    bucket: IntervalQuery = "1 day",
    hours_ago: HoursAgoQuery = 24 * 31 * 3,
    hours_until: HoursUntilQuery = 0,
    db_session: Session = Depends(get_session),
):
    start, end = build_time_window(hours_ago, hours_until)
    bucket_expression = time_bucket(validate_bucket_interval(bucket), YouTubeWatchEvent.time)
    query = _video_stats_query(bucket_expression, start, end, video_id=video_id).order_by(
        bucket_expression.desc(),
        YouTubeWatchEvent.video_id,
    )

    try:
        results = db_session.exec(query).fetchall()
    except SQLAlchemyError as exc:
        logger.warning("Video stats query failed: %s", exc)
        raise HTTPException(
            status_code=400,
            detail="Invalid analytics query.",
        ) from exc

    return [_row_to_video_stat(row) for row in results]
