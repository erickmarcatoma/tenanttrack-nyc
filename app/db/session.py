"""Database engine and sessions. Alerts are disabled when DATABASE_URL is empty."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings


def normalize_url(url: str) -> str:
    """Hosted Postgres gives postgres:// URLs; SQLAlchemy needs the psycopg driver name."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


@lru_cache
def get_engine(url: str) -> Engine:
    url = normalize_url(url)
    if url in ("sqlite://", "sqlite:///:memory:"):
        # One shared in-memory database (used by tests).
        return create_engine(
            url, connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
    return create_engine(url, pool_pre_ping=True)


def alerts_enabled() -> bool:
    return bool(get_settings().database_url)


def session_factory() -> sessionmaker[Session]:
    return sessionmaker(get_engine(get_settings().database_url), expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency."""
    with session_factory()() as session:
        yield session
