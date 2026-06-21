import numpy as np
import pytest

from app.analytics.power import aggregate_mean_max, mean_max, normalized_power


def test_constant_power_mean_max_equals_constant():
    stream = [200.0] * 3700  # just over an hour at 200 W
    mm = mean_max(stream)
    assert set(mm) == {1, 5, 15, 30, 60, 180, 300, 480, 720, 1200, 1800, 3600}
    for v in mm.values():
        assert v == pytest.approx(200.0)


def test_durations_longer_than_ride_are_omitted():
    mm = mean_max([150.0] * 120)  # 2-minute ride
    assert 60 in mm and 180 not in mm


def test_burst_is_captured_at_short_durations():
    # 60 s @ 100 W, then 10 s @ 300 W, then 60 s @ 100 W
    stream = [100.0] * 60 + [300.0] * 10 + [100.0] * 60
    mm = mean_max(stream)
    assert mm[1] == pytest.approx(300.0)
    assert mm[5] == pytest.approx(300.0)
    # best 15 s window: 10 s @ 300 + 5 s @ 100 = 3500 / 15
    assert mm[15] == pytest.approx(3500 / 15)


def test_nan_treated_as_zero():
    stream = [200.0, np.nan, 200.0, np.nan] * 30
    mm = mean_max(stream)
    assert mm[60] == pytest.approx(100.0)


def test_np_equals_avg_for_constant_power():
    assert normalized_power([250.0] * 1800) == pytest.approx(250.0)


def test_np_exceeds_avg_for_variable_power():
    # 5-min blocks alternating 100/300 W: avg = 200, NP must be higher
    stream = ([100.0] * 300 + [300.0] * 300) * 4
    np_w = normalized_power(stream)
    avg = float(np.mean(stream))
    assert avg == pytest.approx(200.0)
    assert np_w > avg + 10


def test_np_edge_cases():
    assert normalized_power([]) is None
    assert normalized_power([100.0] * 10) == pytest.approx(100.0)  # < 30 s -> plain mean


def test_aggregate_mean_max_takes_elementwise_max():
    agg = aggregate_mean_max([{60: 250.0, 300: 220.0}, {60: 240.0, 300: 230.0, 1200: 200.0}])
    assert agg == {60: 250.0, 300: 230.0, 1200: 200.0}
