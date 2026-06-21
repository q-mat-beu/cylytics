import pytest

from app.analytics.ftp import (
    CP_FIT_DURATIONS,
    estimate_ftp,
    filter_maximal_efforts,
    fit_cp_model,
)


def hyperbolic_best(cp: float, w_prime: float) -> dict[int, float]:
    """Perfect 2-parameter PD curve at the fit durations."""
    return {d: cp + w_prime / d for d in CP_FIT_DURATIONS}


def test_cp_fit_recovers_exact_parameters():
    best = hyperbolic_best(cp=250.0, w_prime=20_000.0)
    cp, w_prime, r2, durations = fit_cp_model(best)
    assert cp == pytest.approx(250.0, abs=1e-6)
    assert w_prime == pytest.approx(20_000.0, rel=1e-9)
    assert r2 == pytest.approx(1.0)
    assert durations == sorted(CP_FIT_DURATIONS)


def test_estimate_ftp_prefers_cp_model():
    est = estimate_ftp(hyperbolic_best(cp=250.0, w_prime=20_000.0))
    assert est.method == "cp_model"
    assert est.ftp_w == pytest.approx(250.0, abs=0.1)
    assert est.w_prime_j == pytest.approx(20_000, abs=1)
    # p20 cross-check: P(1200) = 266.67 -> 0.95 * that
    assert est.p20_ftp_w == pytest.approx(0.95 * (250 + 20_000 / 1200), abs=0.1)


def test_flat_curve_falls_back_to_p20():
    # All durations at ~the same power (easy riding, never tested short efforts):
    # the filter collapses these to a single point, so no CP fit is possible.
    best = {d: 200.0 for d in CP_FIT_DURATIONS}
    assert len(filter_maximal_efforts(best)) == 1
    est = estimate_ftp(best)
    assert est.method == "p20"
    assert est.ftp_w == pytest.approx(190.0)


def test_too_few_points_falls_back_to_p20():
    est = estimate_ftp({1200: 260.0, 300: 320.0})
    assert est.method == "p20"
    assert est.ftp_w == pytest.approx(247.0)


def test_no_data_at_all():
    est = estimate_ftp({})
    assert est.method == "none"
    assert est.ftp_w is None


def test_filter_drops_non_maximal_shorter_efforts():
    best = hyperbolic_best(cp=250.0, w_prime=20_000.0)
    best[300] = best[480] * 1.01  # 5-min effort barely above 8-min -> not maximal
    kept = filter_maximal_efforts(best)
    assert 300 not in kept
    assert {180, 480, 720, 1200} <= set(kept)


def test_degenerate_fit_rejected():
    # Increasing power with duration is physically impossible for mean-max.
    best = {180: 200.0, 300: 250.0, 480: 300.0, 720: 350.0, 1200: 400.0}
    assert fit_cp_model(best) is None
