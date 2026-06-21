"""FIT file parsing: raw record messages -> 1 Hz streams.

Split in two layers so the resampling logic is testable without binary FIT
fixtures: `iter_fit_records` does the fitdecode I/O, `records_to_streams` is a
pure transformation over plain dicts.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from datetime import datetime

import fitdecode

MPS_TO_KMH = 3.6
# FIT stores GPS position in "semicircles"; degrees = semicircles * 180 / 2^31.
SEMICIRCLE_TO_DEG = 180.0 / 2**31


def _to_degrees(value: float | int | None) -> float | None:
    """Normalize a FIT position field to degrees.

    fitdecode may hand us raw semicircles (huge integers) or already-scaled
    degrees depending on the file; anything outside [-180, 180] is semicircles.
    """
    if value is None:
        return None
    v = float(value)
    return v * SEMICIRCLE_TO_DEG if abs(v) > 180 else v


@dataclass
class Streams:
    """1 Hz aligned streams; index = seconds since start. None = missing sample."""

    start_time_utc: datetime | None = None
    power_w: list[float | None] = field(default_factory=list)
    hr_bpm: list[float | None] = field(default_factory=list)
    cadence_rpm: list[float | None] = field(default_factory=list)
    speed_kmh: list[float | None] = field(default_factory=list)
    altitude_m: list[float | None] = field(default_factory=list)
    lat: list[float | None] = field(default_factory=list)
    lon: list[float | None] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.power_w)


def iter_fit_records(fit_bytes: bytes):
    """Yield plain dicts for each `record` message in a FIT file."""
    with fitdecode.FitReader(io.BytesIO(fit_bytes)) as reader:
        for frame in reader:
            if isinstance(frame, fitdecode.FitDataMessage) and frame.name == "record":
                yield {f.name: f.value for f in frame.fields}


def records_to_streams(records: list[dict]) -> Streams:
    """Resample record messages onto a 1 Hz grid keyed by timestamp offsets.

    Garmin records are usually 1 Hz already ("smart recording" gaps are filled
    with None). Speed prefers `enhanced_speed` (m/s) and is converted to km/h;
    altitude prefers `enhanced_altitude` (m).
    """
    timed = [r for r in records if r.get("timestamp") is not None]
    if not timed:
        return Streams()

    start = timed[0]["timestamp"]
    end = timed[-1]["timestamp"]
    n = int((end - start).total_seconds()) + 1
    streams = Streams(
        start_time_utc=start.replace(tzinfo=None),
        power_w=[None] * n,
        hr_bpm=[None] * n,
        cadence_rpm=[None] * n,
        speed_kmh=[None] * n,
        altitude_m=[None] * n,
        lat=[None] * n,
        lon=[None] * n,
    )
    for r in timed:
        i = int((r["timestamp"] - start).total_seconds())
        if not 0 <= i < n:
            continue
        if (v := r.get("power")) is not None:
            streams.power_w[i] = float(v)
        if (v := r.get("heart_rate")) is not None:
            streams.hr_bpm[i] = float(v)
        if (v := r.get("cadence")) is not None:
            streams.cadence_rpm[i] = float(v)
        speed = r.get("enhanced_speed", r.get("speed"))
        if speed is not None:
            streams.speed_kmh[i] = float(speed) * MPS_TO_KMH
        alt = r.get("enhanced_altitude", r.get("altitude"))
        if alt is not None:
            streams.altitude_m[i] = float(alt)
        lat = _to_degrees(r.get("position_lat"))
        lon = _to_degrees(r.get("position_long"))
        if lat is not None and lon is not None:
            streams.lat[i] = lat
            streams.lon[i] = lon
    return streams


def parse_fit(fit_bytes: bytes) -> Streams:
    return records_to_streams(list(iter_fit_records(fit_bytes)))
