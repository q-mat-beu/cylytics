"""FTP estimation: 20-minute rule and the 2-parameter Critical Power model.

The CP model assumes P(t) = CP + W'/t for near-maximal efforts in roughly the
3-30 minute range. Multiplying by t gives the linear form W(t) = CP*t + W',
so a least-squares line through (t, t*P_best(t)) yields CP (slope, ~FTP) and
W' (intercept, anaerobic work capacity in joules).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

# Durations used to fit the CP model (seconds): 3, 5, 8, 12, 20 min.
CP_FIT_DURATIONS: tuple[int, ...] = (180, 300, 480, 720, 1200)
P20_DURATION = 1200


@dataclass
class FtpEstimate:
    ftp_w: float | None  # best available estimate (CP if fit ok, else p20)
    method: str  # 'cp_model' | 'p20' | 'none'
    cp_w: float | None = None
    w_prime_j: float | None = None
    p20_ftp_w: float | None = None  # 0.95 * best 20-min power
    fit_durations: list[int] = field(default_factory=list)
    r_squared: float | None = None


def filter_maximal_efforts(
    best: dict[int, float], durations: tuple[int, ...] = CP_FIT_DURATIONS
) -> dict[int, float]:
    """Keep only durations whose power is plausible for a hyperbolic PD curve.

    Mean-max power must be non-increasing with duration. A point that is barely
    below (or above) its shorter neighbour usually means the longer effort was
    the genuinely maximal one and the shorter duration was never tested in
    isolation - including it would flatten the fit. We drop any duration whose
    power is within 2% of a *longer* duration's power, keeping the longer one.
    """
    points = {d: best[d] for d in durations if d in best and best[d] > 0}
    if len(points) < 2:
        return points
    ds = sorted(points)
    keep: dict[int, float] = {}
    for i, d in enumerate(ds):
        longer = [points[d2] for d2 in ds[i + 1 :]]
        if longer and points[d] <= max(longer) * 1.02:
            continue  # not a distinct maximal effort at this duration
        keep[d] = points[d]
    return keep


def fit_cp_model(best: dict[int, float]) -> tuple[float, float, float, list[int]] | None:
    """Fit W = CP*t + W' over filtered efforts. Returns (cp, w', r^2, durations) or None."""
    points = filter_maximal_efforts(best)
    if len(points) < 3:
        return None
    t = np.array(sorted(points), dtype=float)
    w = np.array([points[int(d)] * d for d in t])
    slope, intercept = np.polyfit(t, w, 1)
    if slope <= 0 or intercept < 0:
        return None  # physically meaningless fit
    pred = slope * t + intercept
    ss_res = float(np.sum((w - pred) ** 2))
    ss_tot = float(np.sum((w - w.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 1.0
    return float(slope), float(intercept), r2, [int(d) for d in t]


def estimate_ftp(best: dict[int, float]) -> FtpEstimate:
    """Estimate FTP from an aggregated mean-max power dict (duration_s -> watts)."""
    p20 = best.get(P20_DURATION)
    p20_ftp = 0.95 * p20 if p20 else None

    fit = fit_cp_model(best)
    if fit is not None:
        cp, w_prime, r2, durations = fit
        # Guard against degenerate fits: CP should not exceed best 20-min power.
        if p20 is None or cp <= p20 * 1.02:
            return FtpEstimate(
                ftp_w=round(cp, 1),
                method="cp_model",
                cp_w=round(cp, 1),
                w_prime_j=round(w_prime),
                p20_ftp_w=round(p20_ftp, 1) if p20_ftp else None,
                fit_durations=durations,
                r_squared=round(r2, 4),
            )
    if p20_ftp is not None:
        return FtpEstimate(ftp_w=round(p20_ftp, 1), method="p20", p20_ftp_w=round(p20_ftp, 1))
    return FtpEstimate(ftp_w=None, method="none")
