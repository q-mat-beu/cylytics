"""Pure geometry helpers for route polylines: extraction, downsampling, bounds.

A "point" is a (lat, lon) tuple in degrees. These functions have no I/O so they
are trivially unit-testable.
"""

from __future__ import annotations

Point = tuple[float, float]

PREVIEW_POINTS = 40  # compact polyline stored per ride for list sparklines
DETAIL_POINTS = 1000  # denser polyline served for the ride-detail map


def route_points(lat: list[float | None], lon: list[float | None]) -> list[Point]:
    """Pair up lat/lon streams, keeping only samples where both are present."""
    return [
        (float(la), float(lo))
        for la, lo in zip(lat, lon, strict=False)
        if la is not None and lo is not None
    ]


def downsample(points: list[Point], n: int) -> list[Point]:
    """Even-stride downsample to at most `n` points, always keeping first and last."""
    if n < 2:
        raise ValueError("n must be >= 2")
    count = len(points)
    if count <= n:
        return list(points)
    step = (count - 1) / (n - 1)
    out = [points[round(i * step)] for i in range(n)]
    out[-1] = points[-1]  # guard against rounding dropping the final point
    return out


def bounds(points: list[Point]) -> list[list[float]] | None:
    """Bounding box as [[min_lat, min_lon], [max_lat, max_lon]], or None if empty."""
    if not points:
        return None
    lats = [p[0] for p in points]
    lons = [p[1] for p in points]
    return [[min(lats), min(lons)], [max(lats), max(lons)]]


def round_points(points: list[Point], ndigits: int = 5) -> list[Point]:
    """Round coordinates (~1 m at 5 dp) to shrink stored/transmitted polylines."""
    return [(round(la, ndigits), round(lo, ndigits)) for la, lo in points]
