from collections.abc import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from app.core.config import get_settings, normalize_database_url


class Base(DeclarativeBase):
    """Shared SQLAlchemy declarative base for ProofDesk ORM models."""


def get_engine(database_url: str | None = None):
    raw_url = database_url or get_settings().normalized_database_url
    url = normalize_database_url(raw_url)
    return create_engine(url, pool_pre_ping=True, future=True)


engine = get_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
