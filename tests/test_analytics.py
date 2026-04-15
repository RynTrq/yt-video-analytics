from datetime import timezone

import pytest
from fastapi import HTTPException

from api.analytics import build_time_window, validate_bucket_interval


@pytest.mark.parametrize(
    ("raw", "normalized"),
    [
        ("1 day", "1 day"),
        ("15 minutes", "15 minutes"),
        (" 2 HOURS ", "2 hours"),
        ("3 weeks", "3 weeks"),
    ],
)
def test_validate_bucket_interval_accepts_supported_intervals(raw, normalized):
    assert validate_bucket_interval(raw) == normalized


@pytest.mark.parametrize(
    "raw",
    [
        "0 day",
        "1 decade",
        "drop table events",
        "1; select now()",
        "100001 days",
    ],
)
def test_validate_bucket_interval_rejects_unsafe_or_unsupported_intervals(raw):
    with pytest.raises(HTTPException) as exc_info:
        validate_bucket_interval(raw)

    assert exc_info.value.status_code == 422


def test_build_time_window_returns_utc_non_empty_window():
    start, end = build_time_window(hours_ago=24, hours_until=1)

    assert start.tzinfo == timezone.utc
    assert end.tzinfo == timezone.utc
    assert start < end


def test_build_time_window_rejects_empty_or_reversed_window():
    with pytest.raises(HTTPException) as exc_info:
        build_time_window(hours_ago=2, hours_until=2)

    assert exc_info.value.status_code == 422
