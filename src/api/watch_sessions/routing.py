import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from api.db.session import get_session
from api.utils import empty_to_none

from .models import WatchSession, WatchSessionCreate

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/", response_model=WatchSession, status_code=201)
def create_watch_session(
    payload: WatchSessionCreate,
    referer: Annotated[str | None, Header(max_length=2048)] = None,
    db_session: Session = Depends(get_session),
):
    data = payload.model_dump()
    obj = WatchSession(**data)
    obj.referer = empty_to_none(referer) or ""
    try:
        db_session.add(obj)
        db_session.commit()
        db_session.refresh(obj)
    except SQLAlchemyError as exc:
        db_session.rollback()
        logger.exception("Failed to create watch session.")
        raise HTTPException(status_code=503, detail="Database write failed.") from exc

    return obj
