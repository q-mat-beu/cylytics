from datetime import UTC, datetime, timedelta

import pytest

from app.garmin.fit import records_to_streams


def ts(seconds: int) -> datetime:
    return datetime(2026, 5, 1, 10, 0, 0, tzinfo=UTC) + timedelta(seconds=seconds)


def test_basic_1hz_records():
    records = [
        {
            "timestamp": ts(i),
            "power": 200,
            "heart_rate": 140,
            "cadence": 90,
            "speed": 10.0,
            "altitude": 120.0,
        }
        for i in range(60)
    ]
    s = records_to_streams(records)
    assert len(s) == 60
    assert s.start_time_utc == datetime(2026, 5, 1, 10, 0, 0)
    assert s.power_w[0] == 200.0
    assert s.hr_bpm[30] == 140.0
    assert s.cadence_rpm[59] == 90.0
    assert s.speed_kmh[0] == pytest.approx(36.0)  # 10 m/s -> km/h
    assert s.altitude_m[0] == 120.0


def test_smart_recording_gaps_become_none():
    # Samples at t=0 and t=5 only: indices 1-4 must be None, not interpolated.
    records = [
        {"timestamp": ts(0), "power": 200},
        {"timestamp": ts(5), "power": 220},
    ]
    s = records_to_streams(records)
    assert len(s) == 6
    assert s.power_w == [200.0, None, None, None, None, 220.0]
    assert s.hr_bpm == [None] * 6


def test_enhanced_fields_preferred():
    records = [
        {
            "timestamp": ts(0),
            "speed": 5.0,
            "enhanced_speed": 10.0,
            "altitude": 100.0,
            "enhanced_altitude": 105.0,
        }
    ]
    s = records_to_streams(records)
    assert s.speed_kmh[0] == pytest.approx(36.0)
    assert s.altitude_m[0] == pytest.approx(105.0)


def test_records_without_timestamp_skipped():
    records = [{"power": 200}, {"timestamp": ts(0), "power": 210}]
    s = records_to_streams(records)
    assert len(s) == 1
    assert s.power_w == [210.0]


def test_empty_input():
    s = records_to_streams([])
    assert len(s) == 0
    assert s.start_time_utc is None


def test_position_semicircles_converted_to_degrees():
    # 50.0° in semicircles = round(50 / (180/2^31)).
    lat_semi = round(50.0 / (180.0 / 2**31))
    lon_semi = round(8.0 / (180.0 / 2**31))
    records = [{"timestamp": ts(0), "position_lat": lat_semi, "position_long": lon_semi}]
    s = records_to_streams(records)
    assert s.lat[0] == pytest.approx(50.0, abs=1e-5)
    assert s.lon[0] == pytest.approx(8.0, abs=1e-5)


def test_position_already_degrees_passed_through():
    records = [{"timestamp": ts(0), "position_lat": 50.0, "position_long": 8.0}]
    s = records_to_streams(records)
    assert s.lat[0] == pytest.approx(50.0)
    assert s.lon[0] == pytest.approx(8.0)


def test_missing_position_is_none():
    records = [{"timestamp": ts(0), "power": 200}]  # no GPS lock
    s = records_to_streams(records)
    assert s.lat == [None]
    assert s.lon == [None]


def test_partial_position_dropped():
    # Only one of lat/lon present -> neither stored (can't place a point).
    records = [{"timestamp": ts(0), "position_lat": 50.0}]
    s = records_to_streams(records)
    assert s.lat == [None] and s.lon == [None]
