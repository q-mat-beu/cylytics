import pytest

from app.geo import bounds, downsample, round_points, route_points


def test_route_points_pairs_and_drops_missing():
    lat = [50.0, None, 50.2, 50.3]
    lon = [8.0, 8.1, None, 8.3]
    assert route_points(lat, lon) == [(50.0, 8.0), (50.3, 8.3)]


def test_route_points_empty():
    assert route_points([None, None], [None, None]) == []


def test_downsample_keeps_first_and_last():
    points = [(float(i), float(i)) for i in range(100)]
    out = downsample(points, 10)
    assert len(out) == 10
    assert out[0] == (0.0, 0.0)
    assert out[-1] == (99.0, 99.0)


def test_downsample_returns_all_when_under_target():
    points = [(1.0, 1.0), (2.0, 2.0)]
    assert downsample(points, 40) == points


def test_downsample_is_monotonic_subsequence():
    points = [(float(i), 0.0) for i in range(50)]
    out = downsample(points, 10)
    lats = [p[0] for p in out]
    assert lats == sorted(lats)  # preserves order, no duplicates out of sequence


def test_downsample_rejects_n_below_2():
    with pytest.raises(ValueError):
        downsample([(0.0, 0.0)], 1)


def test_bounds_box():
    points = [(50.0, 8.0), (50.5, 8.2), (49.9, 8.3)]
    assert bounds(points) == [[49.9, 8.0], [50.5, 8.3]]


def test_bounds_empty_is_none():
    assert bounds([]) is None


def test_round_points():
    assert round_points([(50.123456, 8.654321)]) == [(50.12346, 8.65432)]
