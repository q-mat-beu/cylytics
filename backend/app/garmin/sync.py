"""Incremental sync: Garmin activity list -> FIT download -> streams + best efforts.

Idempotent: activities already in the DB are skipped, so re-running sync only
fetches new rides. Analytics that depend only on one ride (NP, best efforts,
decoupling) are computed here once; cross-ride analytics (FTP, LTHR, PMC) are
computed at query time from the precomputed best_efforts rows.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import geo
from app.analytics.hr import aerobic_decoupling
from app.analytics.power import CANONICAL_DURATIONS, mean_max, normalized_power
from app.db import FIT_DIR, Activity, AthleteSettings, BestEffort, StreamSample, utcnow
from app.garmin.client import GarminSource, is_cycling
from app.garmin.fit import Streams, parse_fit


def route_preview_json(streams: Streams) -> str | None:
    """Compact JSON polyline for list sparklines, or None if the ride has no GPS."""
    points = geo.route_points(streams.lat, streams.lon)
    if not points:
        return None
    preview = geo.round_points(geo.downsample(points, geo.PREVIEW_POINTS))
    return json.dumps([[la, lo] for la, lo in preview])


logger = logging.getLogger(__name__)

PAGE_SIZE = 50


@dataclass
class SyncResult:
    fetched: int = 0
    added: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)
    profile_applied: dict = field(default_factory=dict)


def _to_float_array(values: list[float | None]) -> np.ndarray:
    return np.array([np.nan if v is None else v for v in values], dtype=float)


def _nan_mean(arr: np.ndarray) -> float | None:
    valid = arr[~np.isnan(arr)]
    return round(float(valid.mean()), 1) if len(valid) else None


def build_activity(
    summary: dict, fit_bytes: bytes, fit_path: str | None
) -> tuple[Activity, list[StreamSample], list[BestEffort]]:
    """Pure assembly of DB rows from a Garmin summary + FIT contents."""
    streams = parse_fit(fit_bytes)
    return assemble_rows(summary, streams, fit_path)


def assemble_rows(
    summary: dict, streams: Streams, fit_path: str | None
) -> tuple[Activity, list[StreamSample], list[BestEffort]]:
    activity_id = int(summary["activityId"])
    power = _to_float_array(streams.power_w)
    hr = _to_float_array(streams.hr_bpm)
    cadence = _to_float_array(streams.cadence_rpm)
    speed = _to_float_array(streams.speed_kmh)

    start = streams.start_time_utc
    if start is None and (s := summary.get("startTimeGMT")):
        start = datetime.fromisoformat(s)
    if start is None:
        raise ValueError(f"activity {activity_id}: no start time")

    has_power = bool(len(power)) and not np.all(np.isnan(power))
    np_w = normalized_power(power) if has_power else None
    activity = Activity(
        id=activity_id,
        start_time_utc=start,
        name=summary.get("activityName") or "",
        duration_s=float(summary.get("duration") or len(streams)),
        distance_km=round(float(summary.get("distance") or 0.0) / 1000.0, 2),
        elevation_gain_m=float(summary.get("elevationGain") or 0.0),
        avg_power=_nan_mean(power) if has_power else None,
        normalized_power=round(np_w, 1) if np_w else None,
        avg_hr=_nan_mean(hr),
        max_hr=round(float(np.nanmax(hr)), 1) if len(hr) and not np.all(np.isnan(hr)) else None,
        avg_cadence=_nan_mean(cadence[cadence > 0]) if len(cadence) else None,
        avg_speed_kmh=_nan_mean(speed),
        decoupling_pct=aerobic_decoupling(power, hr)
        if len(power) and len(power) == len(hr)
        else None,
        has_gps=any(la is not None for la in streams.lat),
        route_preview=route_preview_json(streams),
        fit_path=fit_path,
        synced_at=utcnow(),
    )

    samples = [
        StreamSample(
            activity_id=activity_id,
            t_offset_s=i,
            power_w=streams.power_w[i],
            hr_bpm=streams.hr_bpm[i],
            cadence_rpm=streams.cadence_rpm[i],
            speed_kmh=streams.speed_kmh[i],
            altitude_m=streams.altitude_m[i],
            lat=streams.lat[i],
            lon=streams.lon[i],
        )
        for i in range(len(streams))
    ]

    efforts: list[BestEffort] = []
    mm_power = mean_max(power, CANONICAL_DURATIONS) if has_power else {}
    mm_hr = mean_max(hr, CANONICAL_DURATIONS) if len(hr) and not np.all(np.isnan(hr)) else {}
    for d in CANONICAL_DURATIONS:
        pw, hw = mm_power.get(d), mm_hr.get(d)
        if pw is None and hw is None:
            continue
        efforts.append(
            BestEffort(
                activity_id=activity_id,
                duration_s=d,
                max_avg_power_w=round(pw, 1) if pw is not None else None,
                max_avg_hr_bpm=round(hw, 1) if hw is not None else None,
            )
        )
    return activity, samples, efforts


def apply_athlete_profile(source: GarminSource, session: Session) -> dict:
    """Fill weight/sex from the Garmin profile, but never overwrite manual values.

    Returns the fields that were actually applied (empty if none).
    """
    if not hasattr(source, "get_athlete_profile"):
        return {}
    try:
        prof = source.get_athlete_profile()
    except Exception:
        logger.exception("could not fetch Garmin athlete profile")
        return {}
    if not prof:
        return {}

    settings = session.get(AthleteSettings, 1)
    if settings is None:
        settings = AthleteSettings(id=1, sex="unspecified")
        session.add(settings)

    applied: dict = {}
    if settings.weight_kg is None and prof.get("weight_kg"):
        settings.weight_kg = prof["weight_kg"]
        applied["weight_kg"] = prof["weight_kg"]
    # sex may be None on a freshly-constructed row (DB default not yet flushed).
    if settings.sex in (None, "unspecified") and prof.get("sex"):
        settings.sex = prof["sex"]
        applied["sex"] = prof["sex"]
    if applied:
        session.commit()
    return applied


def sync(source: GarminSource, session: Session, max_activities: int = 1000) -> SyncResult:
    result = SyncResult()
    result.profile_applied = apply_athlete_profile(source, session)
    existing_ids = set(session.scalars(select(Activity.id)).all())
    start = 0
    done = False
    while not done and start < max_activities:
        page = source.list_activities(start, PAGE_SIZE)
        if not page:
            break
        start += len(page)
        for summary in page:
            result.fetched += 1
            aid = int(summary["activityId"])
            if not is_cycling(summary):
                result.skipped += 1
                continue
            if aid in existing_ids:
                # Newest-first listing: everything past this point is synced.
                result.skipped += 1
                done = True
                continue
            try:
                fit_bytes = source.download_fit(aid)
                fit_path = FIT_DIR / f"{aid}.fit"
                fit_path.parent.mkdir(parents=True, exist_ok=True)
                fit_path.write_bytes(fit_bytes)
                activity, samples, efforts = build_activity(summary, fit_bytes, str(fit_path))
                session.add(activity)
                session.add_all(samples)
                session.add_all(efforts)
                session.commit()
                result.added += 1
            except Exception as exc:  # keep syncing remaining activities
                session.rollback()
                logger.exception("failed to sync activity %s", aid)
                result.errors.append(f"{aid}: {exc}")
    return result
