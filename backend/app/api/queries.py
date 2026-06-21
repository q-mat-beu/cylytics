"""Cross-ride analytics assembled from precomputed best_efforts and streams."""

from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analytics import cadence as cadence_mod
from app.analytics import ftp as ftp_mod
from app.analytics import hr as hr_mod
from app.analytics import load as load_mod
from app.analytics import profile as profile_mod
from app.db import Activity, AthleteSettings, BestEffort, StreamSample, utcnow

DEFAULT_WINDOW_DAYS = 90


def get_settings(session: Session) -> AthleteSettings:
    settings = session.get(AthleteSettings, 1)
    if settings is None:
        settings = AthleteSettings(id=1)
        session.add(settings)
        session.commit()
    return settings


def _efforts_between(
    session: Session, start: datetime, end: datetime
) -> list[tuple[datetime, int, float | None, float | None]]:
    rows = session.execute(
        select(
            Activity.start_time_utc,
            BestEffort.duration_s,
            BestEffort.max_avg_power_w,
            BestEffort.max_avg_hr_bpm,
        )
        .join(Activity, Activity.id == BestEffort.activity_id)
        .where(Activity.start_time_utc >= start, Activity.start_time_utc <= end)
    ).all()
    return [tuple(r) for r in rows]


def best_power_between(session: Session, start: datetime, end: datetime) -> dict[int, float]:
    agg: dict[int, float] = {}
    for _, d, p, _h in _efforts_between(session, start, end):
        if p is not None and (d not in agg or p > agg[d]):
            agg[d] = p
    return dict(sorted(agg.items()))


def best_hr_between(session: Session, start: datetime, end: datetime) -> dict[int, float]:
    agg: dict[int, float] = {}
    for _, d, _p, h in _efforts_between(session, start, end):
        if h is not None and (d not in agg or h > agg[d]):
            agg[d] = h
    return dict(sorted(agg.items()))


def current_ftp(
    session: Session, window_days: int = DEFAULT_WINDOW_DAYS
) -> tuple[float | None, str]:
    """FTP to use for downstream metrics: manual override beats estimates."""
    settings = get_settings(session)
    if settings.ftp_override:
        return settings.ftp_override, "override"
    now = utcnow()
    est = ftp_mod.estimate_ftp(best_power_between(session, now - timedelta(days=window_days), now))
    return est.ftp_w, est.method


def ftp_overview(session: Session, window_days: int = DEFAULT_WINDOW_DAYS) -> dict:
    """Current estimate plus the eFTP-over-time series (trailing window per ride date)."""
    now = utcnow()
    current = ftp_mod.estimate_ftp(
        best_power_between(session, now - timedelta(days=window_days), now)
    )

    efforts = _efforts_between(session, datetime.min, now)
    ride_dates = sorted({ts.date() for ts, *_ in efforts})
    history = []
    for d in ride_dates:
        end = datetime.combine(d, datetime.max.time())
        start = end - timedelta(days=window_days)
        best = {}
        for ts, dur, p, _h in efforts:
            if p is not None and start <= ts <= end and (dur not in best or p > best[dur]):
                best[dur] = p
        est = ftp_mod.estimate_ftp(best)
        if est.ftp_w is not None:
            history.append(
                {
                    "date": d.isoformat(),
                    "ftp_w": est.ftp_w,
                    "method": est.method,
                    "p20_ftp_w": est.p20_ftp_w,
                    "w_prime_j": est.w_prime_j,
                }
            )
    settings = get_settings(session)
    return {
        "current": current.__dict__,
        "ftp_override": settings.ftp_override,
        "window_days": window_days,
        "history": history,
    }


def power_curve(session: Session, window_days: int = DEFAULT_WINDOW_DAYS) -> dict:
    now = utcnow()
    cur = best_power_between(session, now - timedelta(days=window_days), now)
    prev = best_power_between(
        session, now - timedelta(days=2 * window_days), now - timedelta(days=window_days)
    )
    all_time = best_power_between(session, datetime.min, now)
    return {
        "window_days": window_days,
        "current": [{"duration_s": d, "power_w": p} for d, p in cur.items()],
        "previous": [{"duration_s": d, "power_w": p} for d, p in prev.items()],
        "all_time": [{"duration_s": d, "power_w": p} for d, p in all_time.items()],
    }


def lthr_overview(session: Session, window_days: int = DEFAULT_WINDOW_DAYS) -> dict:
    now = utcnow()
    est = hr_mod.estimate_lthr(best_hr_between(session, now - timedelta(days=window_days), now))
    settings = get_settings(session)

    activities = session.scalars(
        select(Activity)
        .where(Activity.start_time_utc >= now - timedelta(days=2 * window_days))
        .order_by(Activity.start_time_utc)
    ).all()
    ef_trend = [
        {
            "date": a.start_time_utc.date().isoformat(),
            "activity_id": a.id,
            "ef": hr_mod.efficiency_factor(a.normalized_power, a.avg_hr),
            "decoupling_pct": a.decoupling_pct,
        }
        for a in activities
        if hr_mod.efficiency_factor(a.normalized_power, a.avg_hr) is not None
    ]
    return {
        "lthr_bpm": est.lthr_bpm,
        "best_20min_hr": est.best_20min_hr,
        "lthr_override": settings.lthr_override,
        "window_days": window_days,
        "ef_trend": ef_trend,
    }


def cadence_overview(session: Session, window_days: int = DEFAULT_WINDOW_DAYS) -> dict:
    ftp_w, _method = current_ftp(session)
    if not ftp_w:
        return {"error": "no FTP available yet - sync rides with power data first", "bins": []}
    settings = get_settings(session)
    now = utcnow()
    activity_ids = session.scalars(
        select(Activity.id).where(Activity.start_time_utc >= now - timedelta(days=window_days))
    ).all()
    if not activity_ids:
        return {"ftp_w": ftp_w, "bins": [], "optimal_cadence": None}

    rows = session.execute(
        select(StreamSample.power_w, StreamSample.hr_bpm, StreamSample.cadence_rpm).where(
            StreamSample.activity_id.in_(activity_ids)
        )
    ).all()
    power = np.array([r[0] if r[0] is not None else np.nan for r in rows])
    hr = np.array([r[1] if r[1] is not None else np.nan for r in rows])
    cad = np.array([r[2] if r[2] is not None else np.nan for r in rows])
    analysis = cadence_mod.analyze_cadence(
        power,
        hr,
        cad,
        ftp_w=ftp_w,
        band=(settings.cadence_band_low, settings.cadence_band_high),
    )
    return {
        "ftp_w": ftp_w,
        "window_days": window_days,
        "band_low_w": analysis.band_low_w,
        "band_high_w": analysis.band_high_w,
        "optimal_cadence": analysis.optimal_cadence,
        "bins": [b.__dict__ for b in analysis.bins],
    }


def load_overview(session: Session) -> dict:
    ftp_w, method = current_ftp(session)
    activities = session.scalars(select(Activity).order_by(Activity.start_time_utc)).all()
    daily: dict = {}
    for a in activities:
        t = load_mod.tss(a.duration_s, a.normalized_power, ftp_w)
        if t is not None:
            day = a.start_time_utc.date()
            daily[day] = daily.get(day, 0.0) + t
    pmc = load_mod.performance_management(daily, end=utcnow().date())
    return {
        "ftp_w": ftp_w,
        "ftp_method": method,
        "pmc": [
            {"date": p.day.isoformat(), "tss": p.tss, "ctl": p.ctl, "atl": p.atl, "tsb": p.tsb}
            for p in pmc
        ],
    }


def profile_overview(session: Session, window_days: int = DEFAULT_WINDOW_DAYS) -> dict:
    now = utcnow()
    start = now - timedelta(days=window_days)
    settings = get_settings(session)
    best = best_power_between(session, start, now)
    ftp_w, _method = current_ftp(session, window_days=window_days)
    n_rides = (
        session.scalar(select(func.count(Activity.id)).where(Activity.start_time_utc >= start)) or 0
    )

    prof = profile_mod.build_profile(
        best_power=best,
        ftp_w=ftp_w,
        weight_kg=settings.weight_kg,
        sex=settings.sex,
        n_rides=n_rides,
    )
    rt = prof.rider_type
    return {
        "mode": prof.mode,
        "sex": prof.sex,
        "weight_kg": prof.weight_kg,
        "window_days": window_days,
        "n_rides": n_rides,
        "anchors": [
            {
                "key": a.key,
                "duration_s": a.duration_s,
                "watts": a.watts,
                "w_per_kg": a.w_per_kg,
                "score": a.score,
            }
            for a in prof.anchors
        ],
        "rider_type": (
            {
                "label": rt.label,
                "nickname": rt.nickname,
                "confidence": rt.confidence,
                "rationale": rt.rationale,
            }
            if rt
            else None
        ),
    }
