from functools import lru_cache

import timescaledb
from sqlmodel import Session, SQLModel
from timescaledb import create_engine

from api.config import get_settings


@lru_cache
def get_engine():
    database_url = get_settings().require_database_url()
    return create_engine(database_url, timezone="UTC", pool_pre_ping=True)


def init_db() -> None:
    engine = get_engine()
    SQLModel.metadata.create_all(engine)
    timescaledb.metadata.create_all(engine)



def get_session():
    with Session(get_engine()) as session:
        yield session
