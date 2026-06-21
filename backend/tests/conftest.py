from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, utcnow
from app.garmin.fit import Streams


@pytest.fixture
def session() -> Session:
    # One shared in-memory connection: TestClient handles requests in a
    # thread pool, so the default per-thread SQLite behavior breaks.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
    s = SessionLocal()
    yield s
    s.close()
    engine.dispose()


def make_streams(
    blocks: list[tuple[int, float, float, float]],
    start: datetime | None = None,
    speed_kmh: float = 30.0,
    with_gps: bool = True,
) -> Streams:
    """Build synthetic 1 Hz streams from (seconds, power, hr, cadence) blocks.

    GPS, when present, is a simple north-easterly drift from a fixed origin so
    route extraction/bounds have something deterministic to work with.
    """
    power: list[float | None] = []
    hr: list[float | None] = []
    cad: list[float | None] = []
    for n, p, h, c in blocks:
        power += [p] * n
        hr += [h] * n
        cad += [c] * n
    n_total = len(power)
    if with_gps:
        lat = [50.0 + i * 1e-4 for i in range(n_total)]
        lon = [8.0 + i * 1e-4 for i in range(n_total)]
    else:
        lat = [None] * n_total
        lon = [None] * n_total
    return Streams(
        start_time_utc=start or datetime(2026, 5, 1, 10, 0, 0),
        power_w=power,
        hr_bpm=hr,
        cadence_rpm=cad,
        speed_kmh=[speed_kmh] * n_total,
        altitude_m=[100.0] * n_total,
        lat=lat,
        lon=lon,
    )


def make_summary(activity_id: int, start: datetime, type_key: str = "road_biking", **extra) -> dict:
    return {
        "activityId": activity_id,
        "activityName": f"Ride {activity_id}",
        "startTimeGMT": start.strftime("%Y-%m-%d %H:%M:%S"),
        "activityType": {"typeKey": type_key},
        "duration": extra.pop("duration", 3600.0),
        "distance": extra.pop("distance", 30000.0),
        "elevationGain": extra.pop("elevationGain", 250.0),
        **extra,
    }


def days_ago(n: int) -> datetime:
    return utcnow() - timedelta(days=n)
