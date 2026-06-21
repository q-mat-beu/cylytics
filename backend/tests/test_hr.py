import numpy as np
import pytest

from app.analytics.hr import aerobic_decoupling, efficiency_factor, estimate_lthr


def test_lthr_is_95pct_of_best_20min_hr():
    est = estimate_lthr({1200: 180.0})
    assert est.lthr_bpm == pytest.approx(171.0)
    assert est.best_20min_hr == pytest.approx(180.0)


def test_lthr_without_data():
    assert estimate_lthr({}).lthr_bpm is None
    assert estimate_lthr({300: 175.0}).lthr_bpm is None  # no 20-min effort


def test_efficiency_factor():
    assert efficiency_factor(200.0, 100.0) == pytest.approx(2.0)
    assert efficiency_factor(None, 100.0) is None
    assert efficiency_factor(200.0, 0.0) is None


def test_decoupling_with_known_drift():
    # Constant 200 W; HR 140 in first half, 150 in second.
    power = [200.0] * 2400
    hr = [140.0] * 1200 + [150.0] * 1200
    expected = (200 / 140 - 200 / 150) / (200 / 140) * 100  # = 6.67 %
    assert aerobic_decoupling(power, hr) == pytest.approx(expected, abs=0.01)


def test_decoupling_zero_when_steady():
    assert aerobic_decoupling([200.0] * 2400, [140.0] * 2400) == pytest.approx(0.0)


def test_decoupling_requires_20_minutes():
    assert aerobic_decoupling([200.0] * 600, [140.0] * 600) is None


def test_decoupling_ignores_nan_samples():
    power = np.array([200.0] * 2600)
    hr = np.array([140.0] * 1300 + [150.0] * 1300)
    power[::13] = np.nan  # drop ~200 samples; still >= 1200 valid
    result = aerobic_decoupling(power, hr)
    assert result is not None and result > 5.0


def test_decoupling_length_mismatch_raises():
    with pytest.raises(ValueError):
        aerobic_decoupling([200.0] * 10, [140.0] * 9)
