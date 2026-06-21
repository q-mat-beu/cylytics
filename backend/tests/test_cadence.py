import pytest

from app.analytics.cadence import analyze_cadence


def make_block(n: int, power: float, hr: float, cadence: float):
    return [power] * n, [hr] * n, [cadence] * n


def concat(*blocks):
    p, h, c = [], [], []
    for bp, bh, bc in blocks:
        p += bp
        h += bh
        c += bc
    return p, h, c


def test_optimal_cadence_minimizes_hr_per_watt():
    # Same power, different HR per cadence: 85 rpm is cheapest.
    p, h, c = concat(
        make_block(600, 200.0, 135.0, 77.0),
        make_block(600, 200.0, 130.0, 87.0),
        make_block(600, 200.0, 142.0, 97.0),
    )
    result = analyze_cadence(p, h, c, ftp_w=250.0)
    assert result.optimal_cadence == 85
    by_edge = {b.cadence_low: b for b in result.bins}
    assert by_edge[85].hr_per_watt < by_edge[75].hr_per_watt < by_edge[95].hr_per_watt
    assert by_edge[85].n_samples == 600


def test_out_of_band_samples_excluded():
    # FTP 250, band 65-90% = 162.5-225 W: sprints and coasting must not count.
    p, h, c = concat(
        make_block(600, 200.0, 130.0, 87.0),  # in band
        make_block(600, 400.0, 170.0, 102.0),  # sprint - excluded
        make_block(600, 50.0, 100.0, 62.0),  # soft pedaling - excluded
    )
    result = analyze_cadence(p, h, c, ftp_w=250.0)
    edges = {b.cadence_low for b in result.bins}
    assert edges == {85}
    assert result.band_low_w == pytest.approx(162.5)
    assert result.band_high_w == pytest.approx(225.0)


def test_sparse_bins_reported_but_not_optimal():
    p, h, c = concat(
        make_block(600, 200.0, 135.0, 77.0),
        make_block(50, 200.0, 120.0, 92.0),  # cheapest, but only 50 samples
    )
    result = analyze_cadence(p, h, c, ftp_w=250.0)
    assert result.optimal_cadence == 75  # 90 rpm bin lacks samples
    assert {b.cadence_low for b in result.bins} == {75, 90}


def test_no_qualifying_bins():
    p, h, c = make_block(10, 200.0, 130.0, 85.0)
    assert analyze_cadence(p, h, c, ftp_w=250.0).optimal_cadence is None


def test_length_mismatch_raises():
    with pytest.raises(ValueError):
        analyze_cadence([200.0], [130.0, 131.0], [85.0], ftp_w=250.0)
