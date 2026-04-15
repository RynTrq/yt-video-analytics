import re
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import HTTPException, Query

IntervalQuery = Annotated[
    str,
    Query(
        min_length=3,
        max_length=32,
        description="TimescaleDB bucket interval, such as '1 hour', '15 minutes', or '1 day'.",
    ),
]

HoursAgoQuery = Annotated[
    int,
    Query(
        alias="hours-ago",
        ge=1,
        le=24 * 366 * 5,
        description="Start the analytics window this many hours before now.",
    ),
]

HoursUntilQuery = Annotated[
    int,
    Query(
        alias="hours-until",
        ge=0,
        le=24 * 366 * 5,
        description="End the analytics window this many hours before now.",
    ),
]


_INTERVAL_PATTERN = re.compile(
    r"^\s*(?P<count>[1-9]\d{0,4})\s+"
    r"(?P<unit>second|seconds|minute|minutes|hour|hours|day|days|week|weeks|month|months)\s*$",
    re.IGNORECASE,
)


def validate_bucket_interval(value: str) -> str:
    match = _INTERVAL_PATTERN.match(value)
    if not match:
        raise HTTPException(
            status_code=422,
            detail=(
                "Invalid bucket interval. Use a positive integer followed by one of: "
                "seconds, minutes, hours, days, weeks, months."
            ),
        )

    count = int(match.group("count"))
    unit = match.group("unit").lower()
    if count > 10_000:
        raise HTTPException(status_code=422, detail="Bucket interval is too large.")

    return f"{count} {unit}"


def build_time_window(hours_ago: int, hours_until: int) -> tuple[datetime, datetime]:
    if hours_until >= hours_ago:
        raise HTTPException(
            status_code=422,
            detail="hours-until must be smaller than hours-ago so the time window is non-empty.",
        )

    now = datetime.now(timezone.utc)
    return now - timedelta(hours=hours_ago), now - timedelta(hours=hours_until)
