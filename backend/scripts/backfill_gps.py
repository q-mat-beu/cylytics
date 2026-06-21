"""Backfill GPS for rides synced before position capture existed.

    uv run python scripts/backfill_gps.py [--force]

Re-parses each ride's cached FIT file from data/fit/ (no Garmin re-download),
fills in stream lat/lon and the activity's has_gps / route_preview. By default
it skips rides that already have route data; --force reprocesses everything.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select, update

from app.db import Activity, StreamSample, get_session
from app.garmin.fit import parse_fit
from app.garmin.sync import route_preview_json


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--force", action="store_true", help="reprocess rides that already have GPS"
    )
    args = parser.parse_args()

    session = get_session()
    activities = session.scalars(select(Activity)).all()
    updated = skipped = no_fit = no_gps = 0

    for a in activities:
        if a.has_gps and not args.force:
            skipped += 1
            continue
        if not a.fit_path or not Path(a.fit_path).exists():
            no_fit += 1
            continue

        streams = parse_fit(Path(a.fit_path).read_bytes())
        # Write lat/lon back onto the existing stream rows by time offset.
        for i in range(len(streams)):
            la, lo = streams.lat[i], streams.lon[i]
            if la is None or lo is None:
                continue
            session.execute(
                update(StreamSample)
                .where(StreamSample.activity_id == a.id, StreamSample.t_offset_s == i)
                .values(lat=la, lon=lo)
            )
        a.has_gps = any(la is not None for la in streams.lat)
        a.route_preview = route_preview_json(streams)
        session.commit()

        if a.has_gps:
            updated += 1
        else:
            no_gps += 1

    print(
        f"Backfill done: {updated} updated, {no_gps} had no GPS, "
        f"{no_fit} missing FIT file, {skipped} already had GPS (skipped)."
    )


if __name__ == "__main__":
    main()
