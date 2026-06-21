"""REST endpoints. Thin layer over api.queries / garmin.sync."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import geo
from app.api import queries
from app.db import Activity, BestEffort, StreamSample, session_dependency
from app.garmin.sync import sync as run_sync

router = APIRouter(prefix="/api")


def _activity_summary(a: Activity) -> dict:
    return {
        "id": a.id,
        "start_time_utc": a.start_time_utc.isoformat(),
        "name": a.name,
        "duration_s": a.duration_s,
        "distance_km": a.distance_km,
        "elevation_gain_m": a.elevation_gain_m,
        "avg_power": a.avg_power,
        "normalized_power": a.normalized_power,
        "avg_hr": a.avg_hr,
        "max_hr": a.max_hr,
        "avg_cadence": a.avg_cadence,
        "avg_speed_kmh": a.avg_speed_kmh,
        "decoupling_pct": a.decoupling_pct,
        "has_gps": a.has_gps,
        "route_preview": json.loads(a.route_preview) if a.route_preview else None,
    }


@router.post("/sync")
def trigger_sync(session: Session = Depends(session_dependency)):
    from app.garmin.client import GarminConnectSource

    try:
        source = GarminConnectSource()
    except Exception as exc:
        raise HTTPException(
            status_code=401,
            detail=f"Garmin login required - run `uv run python -m app.garmin.login` first ({exc})",
        ) from exc
    result = run_sync(source, session)
    return {
        "fetched": result.fetched,
        "added": result.added,
        "skipped": result.skipped,
        "errors": result.errors,
        "profile_applied": result.profile_applied,
    }


@router.get("/sync/status")
def sync_status(session: Session = Depends(session_dependency)):
    last = session.scalar(select(func.max(Activity.synced_at)))
    count = session.scalar(select(func.count(Activity.id)))
    return {"activity_count": count, "last_synced_at": last.isoformat() if last else None}


@router.get("/activities")
def list_activities(
    limit: int = Query(50, le=500),
    offset: int = 0,
    session: Session = Depends(session_dependency),
):
    activities = session.scalars(
        select(Activity).order_by(Activity.start_time_utc.desc()).limit(limit).offset(offset)
    ).all()
    total = session.scalar(select(func.count(Activity.id)))
    return {"total": total, "activities": [_activity_summary(a) for a in activities]}


@router.get("/activities/{activity_id}")
def activity_detail(activity_id: int, session: Session = Depends(session_dependency)):
    a = session.get(Activity, activity_id)
    if a is None:
        raise HTTPException(status_code=404, detail="activity not found")
    samples = session.execute(
        select(
            StreamSample.t_offset_s,
            StreamSample.power_w,
            StreamSample.hr_bpm,
            StreamSample.cadence_rpm,
            StreamSample.speed_kmh,
            StreamSample.altitude_m,
            StreamSample.lat,
            StreamSample.lon,
        )
        .where(StreamSample.activity_id == activity_id)
        .order_by(StreamSample.t_offset_s)
    ).all()
    # Downsample for the chart: cap at ~1500 points (ceil division).
    step = max(1, -(-len(samples) // 1500))
    efforts = session.execute(
        select(BestEffort.duration_s, BestEffort.max_avg_power_w, BestEffort.max_avg_hr_bpm)
        .where(BestEffort.activity_id == activity_id)
        .order_by(BestEffort.duration_s)
    ).all()
    route = geo.round_points(
        geo.downsample(
            geo.route_points([r[6] for r in samples], [r[7] for r in samples]),
            geo.DETAIL_POINTS,
        )
    )
    return {
        **_activity_summary(a),
        "streams": [
            {
                "t": r[0],
                "power_w": r[1],
                "hr_bpm": r[2],
                "cadence_rpm": r[3],
                "speed_kmh": r[4],
                "altitude_m": r[5],
            }
            for r in samples[::step]
        ],
        "route": [[la, lo] for la, lo in route],
        "bounds": geo.bounds(route),
        "best_efforts": [{"duration_s": r[0], "power_w": r[1], "hr_bpm": r[2]} for r in efforts],
    }


@router.get("/analytics/ftp")
def analytics_ftp(
    window: int = Query(90, ge=14, le=365), session: Session = Depends(session_dependency)
):
    return queries.ftp_overview(session, window_days=window)


@router.get("/analytics/power-curve")
def analytics_power_curve(
    window: int = Query(90, ge=14, le=365), session: Session = Depends(session_dependency)
):
    return queries.power_curve(session, window_days=window)


@router.get("/analytics/lthr")
def analytics_lthr(
    window: int = Query(90, ge=14, le=365), session: Session = Depends(session_dependency)
):
    return queries.lthr_overview(session, window_days=window)


@router.get("/analytics/cadence")
def analytics_cadence(
    window: int = Query(90, ge=14, le=365), session: Session = Depends(session_dependency)
):
    return queries.cadence_overview(session, window_days=window)


@router.get("/analytics/load")
def analytics_load(session: Session = Depends(session_dependency)):
    return queries.load_overview(session)


@router.get("/analytics/profile")
def analytics_profile(
    window: int = Query(90, ge=14, le=365), session: Session = Depends(session_dependency)
):
    return queries.profile_overview(session, window_days=window)


class SettingsUpdate(BaseModel):
    ftp_override: float | None = None
    lthr_override: float | None = None
    weight_kg: float | None = None
    sex: str | None = None
    cadence_band_low: float | None = None
    cadence_band_high: float | None = None


@router.get("/settings")
def get_settings(session: Session = Depends(session_dependency)):
    s = queries.get_settings(session)
    return {
        "ftp_override": s.ftp_override,
        "lthr_override": s.lthr_override,
        "weight_kg": s.weight_kg,
        "sex": s.sex,
        "cadence_band_low": s.cadence_band_low,
        "cadence_band_high": s.cadence_band_high,
    }


@router.put("/settings")
def update_settings(update: SettingsUpdate, session: Session = Depends(session_dependency)):
    fields = update.model_dump(exclude_unset=True)
    if "sex" in fields and fields["sex"] not in ("male", "female", "unspecified"):
        raise HTTPException(status_code=422, detail="sex must be male, female or unspecified")
    s = queries.get_settings(session)
    for field_name, value in fields.items():
        setattr(s, field_name, value)
    session.commit()
    return get_settings(session)
