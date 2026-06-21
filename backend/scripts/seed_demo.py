"""Seed the database with synthetic rides to preview the dashboard without Garmin.

    uv run python scripts/seed_demo.py [--days 120]

Generates a plausible training history: endurance rides, tempo rides and
occasional hard efforts, with slowly improving power. Deletes nothing; skips
if the target activity ids already exist.
"""

from __future__ import annotations

import argparse
import math
import random
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import Activity, get_session, utcnow
from app.garmin.fit import Streams
from app.garmin.sync import assemble_rows


def block(n: int, power: float, hr: float, cadence: float, jitter: random.Random):
    return (
        [max(0.0, power + jitter.gauss(0, 12)) for _ in range(n)],
        [max(60.0, hr + jitter.gauss(0, 2.5)) for _ in range(n)],
        [max(40.0, cadence + jitter.gauss(0, 3)) for _ in range(n)],
    )


def make_ride(day_index: int, days: int, rng: random.Random) -> Streams | None:
    """Returns streams for the ride on this day, or None for a rest day."""
    if rng.random() < 0.45:
        return None
    # Fitness improves over the seeded period: ~215 W -> ~255 W threshold.
    progress = day_index / max(1, days - 1)
    ftp = 215 + 40 * progress
    kind = rng.choices(["endurance", "tempo", "hard"], weights=[5, 3, 2])[0]

    p: list[float] = []
    h: list[float] = []
    c: list[float] = []

    def extend(seconds: int, power: float, hr: float, cadence: float):
        bp, bh, bc = block(seconds, power, hr, cadence, rng)
        p.extend(bp)
        h.extend(bh)
        c.extend(bc)

    base_cadence = rng.choice([78, 83, 88, 93])
    if kind == "endurance":
        extend(rng.randint(4500, 9000), ftp * 0.62, 125, base_cadence)
    elif kind == "tempo":
        extend(900, ftp * 0.55, 118, base_cadence)
        extend(rng.randint(1800, 3600), ftp * 0.82, 148, base_cadence)
        extend(600, ftp * 0.5, 120, base_cadence)
    else:  # hard: warmup + a maximal-ish effort at a random duration + cooldown
        effort_s = rng.choice([180, 300, 480, 720, 1200])
        # Roughly hyperbolic effort power: CP + W'/t with W' ~ 18 kJ.
        effort_w = ftp + 18000 / effort_s
        extend(900, ftp * 0.55, 118, base_cadence)
        extend(effort_s, effort_w, 168 + 8 * (1 - effort_s / 1200), base_cadence + 5)
        extend(900, ftp * 0.45, 122, base_cadence)

    avg_speed_kmh = 26 + 8 * (sum(p) / len(p)) / ftp
    return Streams(
        start_time_utc=None,  # set by caller via summary
        power_w=p,
        hr_bpm=h,
        cadence_rpm=c,
        speed_kmh=[avg_speed_kmh + rng.gauss(0, 3) for _ in p],
        altitude_m=[150 + 60 * math.sin(i / 600) for i in range(len(p))],
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=120)
    args = parser.parse_args()

    rng = random.Random(42)
    session = get_session()
    added = 0
    for day_index in range(args.days):
        streams = make_ride(day_index, args.days, rng)
        if streams is None:
            continue
        start = utcnow() - timedelta(days=args.days - day_index, hours=-10)
        activity_id = 900_000 + day_index
        if session.get(Activity, activity_id):
            continue
        streams.start_time_utc = start
        summary = {
            "activityId": activity_id,
            "activityName": f"Demo ride {day_index + 1}",
            "duration": float(len(streams)),
            "distance": (sum(s for s in streams.speed_kmh if s) / len(streams))
            / 3.6
            * len(streams),
            "elevationGain": 200.0 + day_index,
        }
        activity, samples, efforts = assemble_rows(summary, streams, None)
        session.add(activity)
        session.add_all(samples)
        session.add_all(efforts)
        session.commit()
        added += 1
    print(f"Seeded {added} demo rides.")


if __name__ == "__main__":
    main()
