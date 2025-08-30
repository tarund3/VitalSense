"""
Shared database utilities for VitalSense.
SQLite-first but 100 % portable to Postgres later.
"""

import os
from typing import Generator

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

# --------------------------------------------------------------------------- #
# Engine & Session                                                             #
# --------------------------------------------------------------------------- #
load_dotenv()

DATABASE_URL: str = os.getenv("VITALSENSE_DB_URL", "sqlite:///./vitalsense.db")
_engine_kwargs = (
    {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
)

engine = create_engine(
    DATABASE_URL, echo=False, future=True, connect_args=_engine_kwargs
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

# --------------------------------------------------------------------------- #
# Declarative base                                                             #
# --------------------------------------------------------------------------- #
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a scoped session and cleans up."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
