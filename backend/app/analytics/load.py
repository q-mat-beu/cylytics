"""Training load: TSS per ride, CTL/ATL/TSB performance management chart."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

CTL_TC = 42.0  # fitness time constant (days)
ATL_TC = 7.0  # fatigue time constant (days)


def intensity_factor(np_w: float | None, ftp_w: float | None) -> float | None:
    if not np_w or not ftp_w or ftp_w <= 0:
        return None
    return round(np_w / ftp_w, 3)


def tss(duration_s: float, np_w: float | None, ftp_w: float | None) -> float | None:
    """Training Stress Score: (duration * NP * IF) / (FTP * 3600) * 100."""
    if not np_w or not ftp_w or ftp_w <= 0 or duration_s <= 0:
        return None
    if_ = np_w / ftp_w
    return round(duration_s * np_w * if_ / (ftp_w * 3600.0) * 100.0, 1)


@dataclass
class PmcPoint:
    day: date
    tss: float
    ctl: float
    atl: float
    tsb: float  # form = yesterday's CTL - yesterday's ATL


def performance_management(daily_tss: dict[date, float], end: date | None = None) -> list[PmcPoint]:
    """CTL/ATL as exponentially-weighted means over a continuous daily series.

    Classic Coggan recursion: today = yesterday + (TSS_today - yesterday) / tc.
    Days without rides count as TSS 0. TSB for a day uses the *previous* day's
    CTL/ATL (form going into the day).
    """
    if not daily_tss:
        return []
    start = min(daily_tss)
    end = end or max(daily_tss)
    ctl = atl = 0.0
    out: list[PmcPoint] = []
    day = start
    while day <= end:
        t = daily_tss.get(day, 0.0)
        tsb = ctl - atl
        ctl += (t - ctl) / CTL_TC
        atl += (t - atl) / ATL_TC
        out.append(
            PmcPoint(
                day=day, tss=round(t, 1), ctl=round(ctl, 1), atl=round(atl, 1), tsb=round(tsb, 1)
            )
        )
        day += timedelta(days=1)
    return out
