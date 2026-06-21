"""Thin wrapper around the unofficial garminconnect client.

Everything Garmin-specific lives behind `GarminSource` so sync logic can be
tested with a fake, and a future swap (official API, FIT drop folder) only
touches this file. OAuth tokens persist under TOKENSTORE after
`python -m app.garmin.login`; the server resumes from them without credentials.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Protocol

# Where the interactive login saves OAuth tokens and the server resumes them.
# garminconnect >= 0.3 dropped the old garth ~/.garth store; tokens are now
# JSON written by `client.dump(path)` and reloaded via `login(tokenstore=path)`.
TOKENSTORE = Path(os.environ.get("CYLYTICS_TOKENSTORE", Path.home() / ".garminconnect"))

CYCLING_TYPE_KEYS = {
    "cycling",
    "road_biking",
    "gravel_cycling",
    "mountain_biking",
    "virtual_ride",
    "indoor_cycling",
    "cyclocross",
    "track_cycling",
}


class GarminSource(Protocol):
    def list_activities(self, start: int, limit: int) -> list[dict]:
        """Garmin activity summaries, newest first."""
        ...

    def download_fit(self, activity_id: int) -> bytes:
        """Original-format FIT bytes for one activity."""
        ...

    def get_athlete_profile(self) -> dict:
        """Best-effort `{weight_kg?, sex?}` from the Garmin user profile."""
        ...


def parse_athlete_profile(settings: dict) -> dict:
    """Extract `{weight_kg?, sex?}` from a Garmin user-settings dict.

    Pure so it can be tested without a live client. Garmin nests the useful
    fields under `userData` and stores weight in grams (e.g. 72000) — though
    some payloads use kg, so we accept either. Unknown/empty fields are omitted.
    """
    if not isinstance(settings, dict):
        return {}
    user = settings.get("userData") if isinstance(settings.get("userData"), dict) else settings
    out: dict = {}
    weight = user.get("weight")
    if isinstance(weight, (int, float)) and weight > 0:
        out["weight_kg"] = round(weight / 1000.0 if weight > 1000 else float(weight), 1)
    gender = str(user.get("gender") or "").upper()
    if gender in ("MALE", "FEMALE"):
        out["sex"] = gender.lower()
    return out


class GarminConnectSource:
    def __init__(self) -> None:
        from garminconnect import Garmin

        if not (TOKENSTORE / "garmin_tokens.json").exists():
            raise RuntimeError(
                f"not logged in to Garmin (no tokens at {TOKENSTORE}). "
                "Run `uv run python -m app.garmin.login` first."
            )
        self._client = Garmin()
        # Resume from saved tokens; refreshes them if near expiry. No creds needed.
        self._client.login(tokenstore=str(TOKENSTORE))

    def list_activities(self, start: int, limit: int) -> list[dict]:
        return self._client.get_activities(start, limit)

    def download_fit(self, activity_id: int) -> bytes:
        import io
        import zipfile

        from garminconnect import Garmin

        # Garmin's "original" download is a ZIP containing the .fit file.
        raw = self._client.download_activity(
            activity_id, dl_fmt=Garmin.ActivityDownloadFormat.ORIGINAL
        )
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            fit_names = [n for n in zf.namelist() if n.lower().endswith(".fit")]
            if not fit_names:
                raise ValueError(f"no .fit file in download for activity {activity_id}")
            return zf.read(fit_names[0])

    def get_athlete_profile(self) -> dict:
        try:
            settings = self._client.get_userprofile_settings()
        except Exception:
            return {}
        return parse_athlete_profile(settings or {})


def is_cycling(summary: dict) -> bool:
    type_key = (summary.get("activityType") or {}).get("typeKey", "")
    return type_key in CYCLING_TYPE_KEYS
