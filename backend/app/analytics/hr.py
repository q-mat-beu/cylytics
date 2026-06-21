"""Heart-rate analytics: LTHR estimation, Efficiency Factor, aerobic decoupling."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class LthrEstimate:
    lthr_bpm: float | None
    best_20min_hr: float | None


def estimate_lthr(best_hr: dict[int, float]) -> LthrEstimate:
    """LTHR ~ 95% of the best 20-min average HR across the lookback window.

    Uses the 20-min mean-max HR (from best_efforts), the HR analogue of the
    20-minute FTP test protocol.
    """
    hr20 = best_hr.get(1200)
    if hr20 is None or hr20 <= 0:
        return LthrEstimate(lthr_bpm=None, best_20min_hr=None)
    return LthrEstimate(lthr_bpm=round(0.95 * hr20, 1), best_20min_hr=round(hr20, 1))


def efficiency_factor(np_w: float | None, avg_hr: float | None) -> float | None:
    """EF = Normalized Power / average HR (watts per beat). Rising trend = fitter."""
    if not np_w or not avg_hr or avg_hr <= 0:
        return None
    return round(np_w / avg_hr, 3)


def aerobic_decoupling(power: np.ndarray | list, hr: np.ndarray | list) -> float | None:
    """Pw:HR decoupling: % drift of power/HR ratio between ride halves.

    Positive = HR drifted up relative to power (cardiac drift). < 5% is the
    classic threshold for good aerobic durability. Requires >= 20 min of
    paired samples to be meaningful; returns None otherwise.
    """
    p = np.asarray(power, dtype=float)
    h = np.asarray(hr, dtype=float)
    if len(p) != len(h):
        raise ValueError("power and hr must be the same length")
    valid = ~np.isnan(p) & ~np.isnan(h) & (h > 0)
    p, h = p[valid], h[valid]
    if len(p) < 1200:
        return None
    mid = len(p) // 2
    ratio1 = p[:mid].mean() / h[:mid].mean()
    ratio2 = p[mid:].mean() / h[mid:].mean()
    if ratio1 <= 0:
        return None
    return round((ratio1 - ratio2) / ratio1 * 100.0, 2)
