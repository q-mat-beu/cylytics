"""SQLite persistence layer (SQLAlchemy 2.0 style)."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import ForeignKey, Index, create_engine
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    sessionmaker,
)

DATA_DIR = Path(
    os.environ.get("CYLYTICS_DATA_DIR", Path(__file__).resolve().parent.parent / "data")
)
FIT_DIR = DATA_DIR / "fit"
DB_PATH = DATA_DIR / "cylytics.db"


def utcnow() -> datetime:
    """Naive UTC timestamp (DB stores naive UTC throughout)."""
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class AthleteSettings(Base):
    __tablename__ = "athlete_settings"

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    ftp_override: Mapped[float | None] = mapped_column(default=None)
    lthr_override: Mapped[float | None] = mapped_column(default=None)
    weight_kg: Mapped[float | None] = mapped_column(default=None)
    # 'male' | 'female' | 'unspecified' — selects the rider-profile reference table.
    sex: Mapped[str] = mapped_column(default="unspecified")
    # Steady aerobic band for cadence analysis, as fraction of FTP.
    cadence_band_low: Mapped[float] = mapped_column(default=0.65)
    cadence_band_high: Mapped[float] = mapped_column(default=0.90)


class Activity(Base):
    __tablename__ = "activities"

    id: Mapped[int] = mapped_column(primary_key=True)  # Garmin activity id
    start_time_utc: Mapped[datetime]
    name: Mapped[str] = mapped_column(default="")
    duration_s: Mapped[float] = mapped_column(default=0.0)
    distance_km: Mapped[float] = mapped_column(default=0.0)
    elevation_gain_m: Mapped[float] = mapped_column(default=0.0)
    avg_power: Mapped[float | None] = mapped_column(default=None)
    normalized_power: Mapped[float | None] = mapped_column(default=None)
    avg_hr: Mapped[float | None] = mapped_column(default=None)
    max_hr: Mapped[float | None] = mapped_column(default=None)
    avg_cadence: Mapped[float | None] = mapped_column(default=None)
    avg_speed_kmh: Mapped[float | None] = mapped_column(default=None)
    decoupling_pct: Mapped[float | None] = mapped_column(default=None)
    has_gps: Mapped[bool] = mapped_column(default=False)
    # Compact ~40-point route polyline as JSON ([[lat, lon], ...]) for list sparklines.
    route_preview: Mapped[str | None] = mapped_column(default=None)
    fit_path: Mapped[str | None] = mapped_column(default=None)
    synced_at: Mapped[datetime] = mapped_column(default=utcnow)

    samples: Mapped[list[StreamSample]] = relationship(
        back_populates="activity", cascade="all, delete-orphan", lazy="noload"
    )
    best_efforts: Mapped[list[BestEffort]] = relationship(
        back_populates="activity", cascade="all, delete-orphan", lazy="noload"
    )


class StreamSample(Base):
    """1 Hz samples extracted from the FIT file. Speed stored in km/h."""

    __tablename__ = "streams"

    activity_id: Mapped[int] = mapped_column(
        ForeignKey("activities.id", ondelete="CASCADE"), primary_key=True
    )
    t_offset_s: Mapped[int] = mapped_column(primary_key=True)
    power_w: Mapped[float | None] = mapped_column(default=None)
    hr_bpm: Mapped[float | None] = mapped_column(default=None)
    cadence_rpm: Mapped[float | None] = mapped_column(default=None)
    speed_kmh: Mapped[float | None] = mapped_column(default=None)
    altitude_m: Mapped[float | None] = mapped_column(default=None)
    lat: Mapped[float | None] = mapped_column(default=None)
    lon: Mapped[float | None] = mapped_column(default=None)

    activity: Mapped[Activity] = relationship(back_populates="samples")


class BestEffort(Base):
    """Mean-maximal power/HR at canonical durations, precomputed at sync time."""

    __tablename__ = "best_efforts"

    activity_id: Mapped[int] = mapped_column(
        ForeignKey("activities.id", ondelete="CASCADE"), primary_key=True
    )
    duration_s: Mapped[int] = mapped_column(primary_key=True)
    max_avg_power_w: Mapped[float | None] = mapped_column(default=None)
    max_avg_hr_bpm: Mapped[float | None] = mapped_column(default=None)

    activity: Mapped[Activity] = relationship(back_populates="best_efforts")


Index("ix_activities_start", Activity.start_time_utc)
Index("ix_best_efforts_duration", BestEffort.duration_s)

_engine = None
_SessionLocal: sessionmaker[Session] | None = None


def get_engine():
    global _engine
    if _engine is None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        FIT_DIR.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(f"sqlite:///{DB_PATH}")
        Base.metadata.create_all(_engine)
        _migrate(_engine)
    return _engine


# Columns added after a DB may already exist in the wild. SQLite's
# `create_all` won't ALTER existing tables, so add any missing columns here.
# (name, DDL type, default literal)
_ADDED_COLUMNS = {
    "athlete_settings": [("sex", "VARCHAR", "'unspecified'")],
    "activities": [
        ("has_gps", "BOOLEAN", "0"),
        ("route_preview", "TEXT", "NULL"),
    ],
    "streams": [
        ("lat", "REAL", "NULL"),
        ("lon", "REAL", "NULL"),
    ],
}


def _migrate(engine) -> None:

    with engine.begin() as conn:
        for table, columns in _ADDED_COLUMNS.items():
            existing = {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")}
            for name, ddl_type, default in columns:
                if name not in existing:
                    conn.exec_driver_sql(
                        f"ALTER TABLE {table} ADD COLUMN {name} {ddl_type} DEFAULT {default}"
                    )


def get_session() -> Session:
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine(), expire_on_commit=False)
    return _SessionLocal()


def session_dependency():
    """FastAPI dependency."""
    session = get_session()
    try:
        yield session
    finally:
        session.close()
