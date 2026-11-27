from collections.abc import Iterator
from functools import lru_cache

from fastapi import HTTPException
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


class DatabaseNotConfigured(RuntimeError):
    pass


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    url = get_settings().database_url
    if not url:
        raise DatabaseNotConfigured("DATABASE_URL is required")
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=10)


def get_session() -> Iterator[Session]:
    try:
        factory = sessionmaker(bind=get_engine(), expire_on_commit=False)
    except DatabaseNotConfigured as exc:
        raise HTTPException(status_code=503, detail="Database is not configured.") from exc
    with factory() as session:
        yield session
