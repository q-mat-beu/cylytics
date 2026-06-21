"""API integration tests: seeded in-memory DB -> FastAPI TestClient."""

import pytest
from fastapi.testclient import TestClient

from app.db import session_dependency
from app.garmin.sync import assemble_rows
from app.main import app
from tests.conftest import days_ago, make_streams, make_summary


@pytest.fixture
def client(session):
    app.dependency_overrides[session_dependency] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def seed_ride(session, activity_id: int, start, blocks, with_gps=True, **summary_extra):
    streams = make_streams(blocks, start=start, with_gps=with_gps)
    summary = make_summary(activity_id, start, duration=float(len(streams)), **summary_extra)
    activity, samples, efforts = assemble_rows(summary, streams, None)
    session.add(activity)
    session.add_all(samples)
    session.add_all(efforts)
    session.commit()


@pytest.fixture
def seeded(session):
    """Three rides in the last 90 days incl. hard efforts; one older ride."""
    # Hard ride: maximal-ish 3 / 8 / 20 min efforts with recovery between.
    seed_ride(
        session,
        1,
        days_ago(10),
        [
            (600, 150.0, 120.0, 85.0),
            (180, 360.0, 175.0, 95.0),
            (300, 140.0, 130.0, 80.0),
            (480, 290.0, 168.0, 90.0),
            (300, 140.0, 130.0, 80.0),
            (1200, 265.0, 162.0, 88.0),
            (600, 130.0, 125.0, 82.0),
        ],
    )
    # Steady endurance rides at different cadences for the cadence analysis.
    seed_ride(session, 2, days_ago(5), [(3600, 190.0, 138.0, 87.0)])
    seed_ride(session, 3, days_ago(20), [(3600, 185.0, 142.0, 77.0)])
    # Strong old ride outside the 90-day window (all-time 60-min best).
    seed_ride(session, 4, days_ago(200), [(3600, 230.0, 150.0, 90.0)])
    return session


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_list_activities(client, seeded):
    body = client.get("/api/activities").json()
    assert body["total"] == 4
    assert [a["id"] for a in body["activities"]] == [2, 1, 3, 4]  # newest first
    a = body["activities"][0]
    assert a["avg_speed_kmh"] == pytest.approx(30.0)
    assert a["distance_km"] == pytest.approx(30.0)


def test_activity_detail_with_streams(client, seeded):
    body = client.get("/api/activities/2").json()
    assert body["name"] == "Ride 2"
    assert 0 < len(body["streams"]) <= 1600
    assert body["streams"][0]["power_w"] == 190.0
    durations = [e["duration_s"] for e in body["best_efforts"]]
    assert 1200 in durations and 3600 in durations


def test_activity_detail_404(client, seeded):
    assert client.get("/api/activities/999").status_code == 404


def test_list_includes_gps_preview(client, seeded):
    ride = client.get("/api/activities").json()["activities"][0]
    assert ride["has_gps"] is True
    assert isinstance(ride["route_preview"], list)
    assert len(ride["route_preview"]) <= 40
    assert all(len(pt) == 2 for pt in ride["route_preview"])


def test_detail_includes_route_and_bounds(client, seeded):
    body = client.get("/api/activities/2").json()
    assert len(body["route"]) > 0
    assert len(body["route"]) <= 1000
    # bounds = [[min_lat, min_lon], [max_lat, max_lon]]
    (min_lat, min_lon), (max_lat, max_lon) = body["bounds"]
    assert min_lat <= max_lat and min_lon <= max_lon


def test_gps_less_ride_has_no_route(client, session):
    seed_ride(session, 50, days_ago(3), [(1800, 180.0, 135.0, 85.0)], with_gps=False)
    summary = client.get("/api/activities").json()["activities"][0]
    assert summary["has_gps"] is False
    assert summary["route_preview"] is None
    detail = client.get("/api/activities/50").json()
    assert detail["route"] == []
    assert detail["bounds"] is None


def test_ftp_estimate_from_seeded_efforts(client, seeded):
    body = client.get("/api/analytics/ftp").json()
    current = body["current"]
    # Best 20-min power in window is 265 W; the estimate (CP fit or 95% rule)
    # must land in a plausible neighborhood of that.
    assert current["ftp_w"] is not None
    assert 0.9 * 265 <= current["ftp_w"] <= 1.05 * 265
    assert current["method"] in ("cp_model", "p20")
    assert body["history"], "eFTP history should not be empty"
    assert body["history"][-1]["ftp_w"] == current["ftp_w"]


def test_old_ride_excluded_from_window(client, seeded):
    curve = client.get("/api/analytics/power-curve?window=90").json()
    current_3600 = {p["duration_s"]: p["power_w"] for p in curve["current"]}.get(3600)
    all_time_3600 = {p["duration_s"]: p["power_w"] for p in curve["all_time"]}.get(3600)
    assert all_time_3600 == pytest.approx(230.0)  # the old ride
    assert current_3600 < 230.0  # old ride excluded from window


def test_lthr_and_ef_trend(client, seeded):
    body = client.get("/api/analytics/lthr").json()
    assert body["lthr_bpm"] == pytest.approx(0.95 * 162.0, abs=0.5)
    assert len(body["ef_trend"]) >= 3
    for point in body["ef_trend"]:
        assert point["ef"] is not None


def test_cadence_analysis(client, seeded):
    body = client.get("/api/analytics/cadence").json()
    assert body["optimal_cadence"] is not None
    edges = {b["cadence_low"] for b in body["bins"]}
    assert {75, 85} <= edges  # the two endurance-ride cadences


def test_load_pmc(client, seeded):
    body = client.get("/api/analytics/load").json()
    assert body["ftp_w"] is not None
    assert len(body["pmc"]) >= 190  # continuous series since the old ride
    last = body["pmc"][-1]
    assert set(last) == {"date", "tss", "ctl", "atl", "tsb"}
    assert last["ctl"] > 0


def test_settings_roundtrip_and_override(client, seeded):
    assert client.get("/api/settings").json()["ftp_override"] is None
    updated = client.put("/api/settings", json={"ftp_override": 260.0}).json()
    assert updated["ftp_override"] == 260.0
    load = client.get("/api/analytics/load").json()
    assert load["ftp_w"] == 260.0
    assert load["ftp_method"] == "override"


def test_sync_status_empty(client, session):
    body = client.get("/api/sync/status").json()
    assert body == {"activity_count": 0, "last_synced_at": None}


def test_sync_returns_401_when_not_logged_in(client, monkeypatch):
    import app.garmin.client as gc

    class NotLoggedIn:
        def __init__(self):
            raise RuntimeError("no tokens")

    monkeypatch.setattr(gc, "GarminConnectSource", NotLoggedIn)
    res = client.post("/api/sync")
    assert res.status_code == 401
    assert "login" in res.json()["detail"].lower()


def test_cadence_without_ftp_returns_error(client, session):
    # Empty DB -> no FTP -> cadence analysis can't run.
    body = client.get("/api/analytics/cadence").json()
    assert "error" in body
    assert body["bins"] == []


def test_profile_relative_mode_without_weight(client, seeded):
    body = client.get("/api/analytics/profile").json()
    assert body["mode"] == "relative"  # no weight/sex set in seeded fixture
    assert body["n_rides"] >= 3
    keys = {a["key"] for a in body["anchors"]}
    assert keys == {"neuromuscular", "anaerobic", "vo2max", "threshold"}
    assert all(a["w_per_kg"] is None for a in body["anchors"])  # hidden in relative mode
    thr = next(a for a in body["anchors"] if a["key"] == "threshold")
    assert thr["score"] == pytest.approx(50.0, abs=0.5)
    assert body["rider_type"] is not None


def test_profile_absolute_mode_after_setting_weight_and_sex(client, seeded):
    client.put("/api/settings", json={"weight_kg": 70.0, "sex": "male"})
    body = client.get("/api/analytics/profile").json()
    assert body["mode"] == "absolute"
    assert body["weight_kg"] == 70.0
    assert all(a["w_per_kg"] is not None for a in body["anchors"])
    assert body["rider_type"]["label"] in (
        "Sprinter",
        "Puncheur",
        "All-rounder",
        "Time-trialist",
    )


def test_settings_rejects_invalid_sex(client, seeded):
    assert client.put("/api/settings", json={"sex": "other"}).status_code == 422


def test_settings_includes_sex_default(client, seeded):
    assert client.get("/api/settings").json()["sex"] == "unspecified"
