"""Power fundamentals: mean-maximal power curve and Normalized Power.

All functions are pure: numpy arrays in, plain Python out. Streams are assumed
to be 1 Hz with NaN for missing samples (e.g. power meter dropouts); NaN is
treated as 0 W for rolling means, matching how head units record coasting.
"""

from __future__ import annotations

import numpy as np

# Canonical durations (seconds) for which best efforts are precomputed.
CANONICAL_DURATIONS: tuple[int, ...] = (1, 5, 15, 30, 60, 180, 300, 480, 720, 1200, 1800, 3600)


def _rolling_mean_max(values: np.ndarray, window_s: int) -> float | None:
    """Max of the rolling mean over windows of `window_s` samples."""
    if window_s <= 0:
        raise ValueError("window must be positive")
    if len(values) < window_s:
        return None
    cumsum = np.cumsum(np.insert(values, 0, 0.0))
    window_sums = cumsum[window_s:] - cumsum[:-window_s]
    return float(window_sums.max() / window_s)


def mean_max(
    values: list[float | None] | np.ndarray, durations: tuple[int, ...] = CANONICAL_DURATIONS
) -> dict[int, float]:
    """Mean-maximal value for each duration. Durations longer than the ride are omitted."""
    arr = np.asarray(values, dtype=float)
    arr = np.nan_to_num(arr, nan=0.0)
    out: dict[int, float] = {}
    for d in durations:
        m = _rolling_mean_max(arr, d)
        if m is not None:
            out[d] = m
    return out


def normalized_power(power: list[float | None] | np.ndarray) -> float | None:
    """Coggan Normalized Power: 30 s rolling mean -> ^4 -> mean -> ^(1/4).

    Returns plain average power for rides shorter than 30 s, None for empty input.
    """
    arr = np.asarray(power, dtype=float)
    arr = np.nan_to_num(arr, nan=0.0)
    if len(arr) == 0:
        return None
    if len(arr) < 30:
        return float(arr.mean())
    cumsum = np.cumsum(np.insert(arr, 0, 0.0))
    rolling = (cumsum[30:] - cumsum[:-30]) / 30.0
    return float(np.mean(rolling**4) ** 0.25)


def aggregate_mean_max(per_ride: list[dict[int, float]]) -> dict[int, float]:
    """Elementwise max across rides' mean-max dicts -> power-duration curve."""
    out: dict[int, float] = {}
    for mm in per_ride:
        for d, v in mm.items():
            if d not in out or v > out[d]:
                out[d] = v
    return dict(sorted(out.items()))
