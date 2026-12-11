"""
GPRD - SQLite database connection and session management.
"""

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from config.paths import paths, ensure_directories
from config.settings import settings


# ---------------------------------------------------------
# Prepare database directory
# ---------------------------------------------------------

ensure_directories(paths)


# ---------------------------------------------------------
# Database URL
# ---------------------------------------------------------

DATABASE_URL = (
    f"sqlite+pysqlite:///{paths.database_file.as_posix()}"
)


# ---------------------------------------------------------
# Create SQLAlchemy engine
# ---------------------------------------------------------

engine: Engine = create_engine(
    DATABASE_URL,
    echo=settings.database_echo,
    connect_args={
        "check_same_thread": False,
        "timeout": 30,
    },
    pool_pre_ping=True,
)


# ---------------------------------------------------------
# Enable SQLite foreign-key constraints
# ---------------------------------------------------------

@event.listens_for(engine, "connect")
def enable_foreign_keys(dbapi_connection, connection_record):
    """Enable foreign-key enforcement for every SQLite connection."""

    cursor = dbapi_connection.cursor()

    cursor.execute("PRAGMA foreign_keys=ON")

    cursor.close()


# ---------------------------------------------------------
# Session factory
# ---------------------------------------------------------

SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


# ---------------------------------------------------------
# Managed database session
# ---------------------------------------------------------

@contextmanager
def get_session() -> Generator[Session, None, None]:
    """
    Provide a database session with automatic cleanup.

    Usage:
        with get_session() as session:
            session.add(...)
    """

    session = SessionLocal()

    try:
        yield session
        session.commit()

    except Exception:
        session.rollback()
        raise

    finally:
        session.close()