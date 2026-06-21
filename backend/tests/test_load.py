from datetime import date

import pytest

from app.analytics.load import intensity_factor, performance_management, tss


def test_one_hour_at_ftp_is_100_tss():
    assert tss(3600, np_w=250.0, ftp_w=250.0) == pytest.approx(100.0)
    assert intensity_factor(250.0, 250.0) == pytest.approx(1.0)


def test_tss_scales_with_intensity_squared():
    # Half intensity for the same duration -> quarter the TSS.
    assert tss(3600, np_w=125.0, ftp_w=250.0) == pytest.approx(25.0)


def test_tss_without_ftp_or_power():
    assert tss(3600, np_w=None, ftp_w=250.0) is None
    assert tss(3600, np_w=200.0, ftp_w=None) is None


def test_pmc_first_day_recursion():
    pmc = performance_management({date(2026, 1, 1): 100.0})
    assert len(pmc) == 1
    p = pmc[0]
    assert p.ctl == pytest.approx(100 / 42, abs=0.05)
    assert p.atl == pytest.approx(100 / 7, abs=0.05)
    assert p.tsb == 0.0  # form going into day 1 is zero


def test_pmc_fills_rest_days_and_decays():
    pmc = performance_management({date(2026, 1, 1): 100.0, date(2026, 1, 10): 50.0})
    assert len(pmc) == 10  # continuous daily series
    rest = pmc[1]
    assert rest.tss == 0.0
    assert rest.ctl < pmc[0].ctl  # decays without load
    # After a hard day, form goes negative (fatigue outpaces fitness).
    assert rest.tsb < 0


def test_pmc_converges_to_steady_tss():
    # Constant 100 TSS/day for a long time: CTL and ATL both -> 100.
    days = {date(2025, 1, 1) + __import__("datetime").timedelta(days=i): 100.0 for i in range(400)}
    pmc = performance_management(days)
    assert pmc[-1].ctl == pytest.approx(100.0, abs=0.5)
    assert pmc[-1].atl == pytest.approx(100.0, abs=0.5)
    assert pmc[-1].tsb == pytest.approx(0.0, abs=0.5)


def test_pmc_empty():
    assert performance_management({}) == []
