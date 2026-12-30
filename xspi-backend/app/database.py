"""Database engine and session management.

The platform targets MySQL in production but runs unchanged on SQLite for
local development and for PythonAnywhere free accounts created after the
MySQL cutoff (2026-01-15 US / 2026-01-08 EU). All models stick to portable
SQLAlchemy types so both backends work with the same code and migrations.
"""
from __future__ import annotations

import datetime as _dt
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


def utcnow() -> _dt.datetime:
    """Naive UTC timestamp — the platform stores all times as naive UTC."""
    return _dt.datetime.now(_dt.timezone.utc).replace(tzinfo=None)


def _configure_engine(engine: Engine) -> None:
    """Portable pragmas: WAL + NORMAL sync for SQLite; strict modes for MySQL."""
    if engine.url.get_backend_name() == "sqlite":
        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _record):  # pragma: no cover - driver level
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    elif engine.url.get_backend_name() in ("mysql", "mysql+pymysql"):
        @event.listens_for(engine, "connect")
        def _mysql_modes(dbapi_conn, _record):  # pragma: no cover - driver level
            cursor = dbapi_conn.cursor()
            cursor.execute(
                "SET SESSION sql_mode='STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION'"
            )
            cursor.close()


_settings = get_settings()
engine = create_engine(
    _settings.sqlalchemy_url,
    pool_pre_ping=True,
    future=True,
)
_configure_engine(engine)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: one session per request, always closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
