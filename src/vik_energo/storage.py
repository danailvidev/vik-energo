from __future__ import annotations

import logging
import os
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, String, Text, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session

from .config import settings
from .models import OutageItem

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


class OutageRecord(Base):
    __tablename__ = "outages"

    fingerprint = Column(String(64), primary_key=True)
    source_url = Column(String(2048), nullable=False)
    title = Column(Text, nullable=False)
    body = Column(Text, nullable=False)
    published_at = Column(DateTime, nullable=True)
    notified = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


def _ensure_data_dir() -> None:
    db_path = settings.database_url.removeprefix("sqlite:///")
    data_dir = os.path.dirname(db_path)
    if data_dir:
        os.makedirs(data_dir, exist_ok=True)


def get_engine():
    _ensure_data_dir()
    return create_engine(settings.database_url, connect_args={"check_same_thread": False})


_engine = None


def engine():
    global _engine
    if _engine is None:
        _engine = get_engine()
        Base.metadata.create_all(_engine)
        with Session(_engine) as session:
            session.execute(text("PRAGMA journal_mode=WAL"))
            session.commit()
    return _engine


def is_seen(item: OutageItem) -> bool:
    with Session(engine()) as session:
        return session.get(OutageRecord, item.fingerprint) is not None


def mark_seen(item: OutageItem) -> None:
    with Session(engine()) as session:
        record = OutageRecord(
            fingerprint=item.fingerprint,
            source_url=item.source_url,
            title=item.title,
            body=item.body,
            published_at=item.published_at,
            notified=True,
            created_at=datetime.utcnow(),
        )
        session.merge(record)
        session.commit()
    logger.debug("Stored outage: %s", item.fingerprint[:12])


def get_recent(limit: int = 20) -> list[OutageRecord]:
    with Session(engine()) as session:
        return (
            session.query(OutageRecord)
            .order_by(OutageRecord.created_at.desc())
            .limit(limit)
            .all()
        )
