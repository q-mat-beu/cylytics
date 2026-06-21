"""Cadence efficiency: which pedaling frequency costs the fewest heartbeats per watt.

Samples are restricted to a steady aerobic power band (default 65-90% FTP) so
that sprints, coasting and anaerobic surges don't distort the comparison, then
binned by cadence. Cardiac cost = mean(HR) / mean(power) per bin; the bin with
the lowest cost (subject to a minimum sample count) is the most efficient cadence.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

CADENCE_BINS = list(range(60, 115, 5))  # 60-64, 65-69, ..., 110-114 rpm
MIN_SAMPLES_PER_BIN = 300  # 5 min of riding in a bin before we trust it


@dataclass
class CadenceBin:
    cadence_low: int  # inclusive lower edge of the 5 rpm bin
    n_samples: int
    avg_power_w: float
    avg_hr_bpm: float
    hr_per_watt: float


@dataclass
class CadenceAnalysis:
    bins: list[CadenceBin]
    optimal_cadence: int | None  # lower edge of the most efficient qualifying bin
    band_low_w: float
    band_high_w: float


def analyze_cadence(
    power: np.ndarray | list,
    hr: np.ndarray | list,
    cadence: np.ndarray | list,
    ftp_w: float,
    band: tuple[float, float] = (0.65, 0.90),
    min_samples: int = MIN_SAMPLES_PER_BIN,
) -> CadenceAnalysis:
    p = np.asarray(power, dtype=float)
    h = np.asarray(hr, dtype=float)
    c = np.asarray(cadence, dtype=float)
    if not (len(p) == len(h) == len(c)):
        raise ValueError("power, hr and cadence must be the same length")

    lo, hi = band[0] * ftp_w, band[1] * ftp_w
    valid = ~np.isnan(p) & ~np.isnan(h) & ~np.isnan(c) & (p >= lo) & (p <= hi) & (h > 0) & (c > 0)
    p, h, c = p[valid], h[valid], c[valid]

    bins: list[CadenceBin] = []
    for edge in CADENCE_BINS:
        mask = (c >= edge) & (c < edge + 5)
        n = int(mask.sum())
        if n == 0:
            continue
        avg_p = float(p[mask].mean())
        avg_h = float(h[mask].mean())
        bins.append(
            CadenceBin(
                cadence_low=edge,
                n_samples=n,
                avg_power_w=round(avg_p, 1),
                avg_hr_bpm=round(avg_h, 1),
                hr_per_watt=round(avg_h / avg_p, 4),
            )
        )

    qualifying = [b for b in bins if b.n_samples >= min_samples]
    optimal = min(qualifying, key=lambda b: b.hr_per_watt).cadence_low if qualifying else None
    return CadenceAnalysis(
        bins=bins, optimal_cadence=optimal, band_low_w=round(lo, 1), band_high_w=round(hi, 1)
    )
