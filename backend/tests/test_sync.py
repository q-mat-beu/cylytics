from datetime import datetime

import pytest
from sqlalchemy import func, select

import app.garmin.sync as sync_mod
from app.db import Activity, AthleteSettings, BestEffort, StreamSample
from app.garmin.client import parse_athlete_profile
from app.garmin.sync import assemble_rows, sync
from tests.conftest import make_streams, make_summary


class FakeSource:
    """In-memory GarminSource; FIT bytes are ignored because parse_fit is patched."""

    def __init__(
        self, summaries: list[dict], fail_ids: set[int] = frozenset(), profile: dict | None = None
    ):
        self.summaries = summaries  # newest first, like Garmin
        self.fail_ids = set(fail_ids)
        self.downloads: list[int] = []
        self._profile = profile or {}

    def list_activities(self, start: int, limit: int) -> list[dict]:
        return self.summaries[start : start + limit]

    def download_fit(self, activity_id: int) -> bytes:
        if activity_id in self.fail_ids:
            raise RuntimeError("download failed")
        self.downloads.append(activity_id)
        return b"fake-fit"

    def get_athlete_profile(self) -> dict:
        return self._profile


@pytest.fixture
def patched_streams(monkeypatch, tmp_path):
    """parse_fit returns a steady 40-min ride; FIT files land in tmp."""
    streams = make_streams([(2400, 200.0, 140.0, 88.0)])
    monkeypatch.setattr(sync_mod, "parse_fit", lambda _bytes: streams)
    monkeypatch.setattr(sync_mod, "FIT_DIR", tmp_path)
    return streams


def test_sync_adds_cycling_skips_other_sports(session, patched_streams):
    source = FakeSource(
        [
            make_summary(103, datetime(2026, 6, 3)),
            make_summary(102, datetime(2026, 6, 2), type_key="running"),
            make_summary(101, datetime(2026, 6, 1)),
        ]
    )
    result = sync(source, session)
    assert result.added == 2
    assert result.skipped == 1
    assert result.errors == []
    assert set(session.scalars(select(Activity.id)).all()) == {101, 103}


def test_synced_activity_has_streams_and_best_efforts(session, patched_streams):
    source = FakeSource([make_summary(101, datetime(2026, 6, 1))])
    sync(source, session)

    a = session.get(Activity, 101)
    assert a.avg_power == pytest.approx(200.0)
    assert a.normalized_power == pytest.approx(200.0)
    assert a.avg_hr == pytest.approx(140.0)
    assert a.avg_cadence == pytest.approx(88.0)
    assert a.avg_speed_kmh == pytest.approx(30.0)
    assert a.distance_km == pytest.approx(30.0)
    assert a.decoupling_pct == pytest.approx(0.0)  # perfectly steady ride

    n_samples = session.scalar(select(func.count()).select_from(StreamSample))
    assert n_samples == 2400
    assert a.has_gps is True
    assert a.route_preview is not None  # JSON polyline computed at sync
    efforts = {
        e.duration_s: e
        for e in session.scalars(select(BestEffort).where(BestEffort.activity_id == 101))
    }
    assert efforts[1200].max_avg_power_w == pytest.approx(200.0)
    assert efforts[1200].max_avg_hr_bpm == pytest.approx(140.0)
    assert 3600 not in efforts  # ride is only 40 min


def test_sync_is_idempotent(session, patched_streams):
    source = FakeSource([make_summary(101, datetime(2026, 6, 1))])
    assert sync(source, session).added == 1
    second = sync(source, session)
    assert second.added == 0
    assert second.skipped == 1
    assert source.downloads == [101]  # no re-download


def test_failed_download_does_not_abort_sync(session, patched_streams):
    source = FakeSource(
        [make_summary(103, datetime(2026, 6, 3)), make_summary(101, datetime(2026, 6, 1))],
        fail_ids={103},
    )
    result = sync(source, session)
    assert result.added == 1
    assert len(result.errors) == 1 and result.errors[0].startswith("103:")
    assert session.get(Activity, 101) is not None


def test_fit_file_written_to_disk(session, patched_streams, tmp_path):
    source = FakeSource([make_summary(101, datetime(2026, 6, 1))])
    sync(source, session)
    assert (tmp_path / "101.fit").read_bytes() == b"fake-fit"
    assert session.get(Activity, 101).fit_path == str(tmp_path / "101.fit")


def test_assemble_rows_falls_back_to_summary_start_time():
    streams = make_streams([(60, 200.0, 140.0, 88.0)])
    streams.start_time_utc = None  # FIT had no start; use the summary's GMT time
    summary = make_summary(5, datetime(2026, 6, 1))
    summary["startTimeGMT"] = "2026-06-01 08:30:00"
    activity, _samples, _efforts = assemble_rows(summary, streams, None)
    assert activity.start_time_utc == datetime(2026, 6, 1, 8, 30, 0)


def test_assemble_rows_raises_without_any_start_time():
    streams = make_streams([(60, 200.0, 140.0, 88.0)])
    streams.start_time_utc = None
    summary = make_summary(5, datetime(2026, 6, 1))
    summary.pop("startTimeGMT", None)
    with pytest.raises(ValueError, match="no start time"):
        assemble_rows(summary, streams, None)


def test_assemble_rows_without_power():
    streams = make_streams([(2400, 0.0, 150.0, 0.0)])
    streams.power_w = [None] * 2400
    streams.cadence_rpm = [None] * 2400
    activity, samples, efforts = assemble_rows(make_summary(7, datetime(2026, 6, 1)), streams, None)
    assert activity.avg_power is None
    assert activity.normalized_power is None
    assert activity.avg_hr == pytest.approx(150.0)
    assert all(e.max_avg_power_w is None for e in efforts)
    assert any(e.max_avg_hr_bpm == pytest.approx(150.0) for e in efforts)


# ---- athlete profile auto-pull ----------------------------------------------


def test_parse_athlete_profile_grams_and_gender():
    out = parse_athlete_profile({"userData": {"weight": 72500.0, "gender": "MALE"}})
    assert out == {"weight_kg": 72.5, "sex": "male"}


def test_parse_athlete_profile_accepts_kg_and_flat_dict():
    assert parse_athlete_profile({"weight": 68.0, "gender": "FEMALE"}) == {
        "weight_kg": 68.0,
        "sex": "female",
    }


def test_parse_athlete_profile_ignores_missing_or_bad():
    assert parse_athlete_profile({}) == {}
    assert parse_athlete_profile({"userData": {"weight": 0, "gender": "OTHER"}}) == {}
    assert parse_athlete_profile("nope") == {}


def test_sync_fills_empty_settings_from_profile(session, patched_streams):
    source = FakeSource(
        [make_summary(101, datetime(2026, 6, 1))],
        profile={"weight_kg": 71.0, "sex": "male"},
    )
    result = sync(source, session)
    assert result.profile_applied == {"weight_kg": 71.0, "sex": "male"}
    settings = session.get(AthleteSettings, 1)
    assert settings.weight_kg == 71.0
    assert settings.sex == "male"


def test_sync_does_not_overwrite_manual_settings(session, patched_streams):
    session.add(AthleteSettings(id=1, weight_kg=80.0, sex="female"))
    session.commit()
    source = FakeSource(
        [make_summary(101, datetime(2026, 6, 1))],
        profile={"weight_kg": 71.0, "sex": "male"},
    )
    result = sync(source, session)
    assert result.profile_applied == {}  # manual values preserved
    settings = session.get(AthleteSettings, 1)
    assert settings.weight_kg == 80.0
    assert settings.sex == "female"


def test_sync_survives_profile_fetch_error(session, patched_streams):
    """A failing Garmin profile call must not abort the ride sync."""

    class RaisingProfileSource(FakeSource):
        def get_athlete_profile(self):
            raise RuntimeError("profile endpoint down")

    source = RaisingProfileSource([make_summary(101, datetime(2026, 6, 1))])
    result = sync(source, session)
    assert result.added == 1
    assert result.profile_applied == {}


def test_sync_without_profile_method_is_fine(session, patched_streams):
    """A source predating get_athlete_profile must still sync (hasattr guard)."""

    class MinimalSource:
        def list_activities(self, start, limit):
            return [make_summary(101, datetime(2026, 6, 1))][start : start + limit]

        def download_fit(self, activity_id):
            return b"fake-fit"

    result = sync(MinimalSource(), session)
    assert result.added == 1
    assert result.profile_applied == {}
