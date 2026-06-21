import pytest

from app.analytics.profile import (
    BALANCED_SPREAD,
    build_profile,
    classify,
    score_wkg,
    wkg_for_score,
)
from app.analytics.profile_tables import MALE

# ---- scoring ----------------------------------------------------------------


def test_score_clamps_below_and_above():
    bp = MALE["threshold"]
    assert score_wkg(0.5, bp) == 0.0
    assert score_wkg(99.0, bp) == 100.0


def test_score_hits_table_breakpoints():
    bp = MALE["threshold"]  # (2.3,0) ... (4.3,50) ... (6.6,100)
    assert score_wkg(2.3, bp) == 0.0
    assert score_wkg(4.3, bp) == 50.0
    assert score_wkg(6.6, bp) == 100.0


def test_score_interpolates_linearly():
    bp = MALE["threshold"]  # midpoint of (4.3,50)-(5.4,75)
    assert score_wkg((4.3 + 5.4) / 2, bp) == pytest.approx(62.5)


def test_score_is_monotonic():
    bp = MALE["vo2max"]
    prev = -1.0
    for wkg in [w / 10 for w in range(20, 90)]:
        s = score_wkg(wkg, bp)
        assert s >= prev
        prev = s


def test_wkg_for_score_inverts_scoring():
    bp = MALE["threshold"]
    assert wkg_for_score(50.0, bp) == pytest.approx(4.3)
    assert score_wkg(wkg_for_score(70.0, bp), bp) == pytest.approx(70.0)


# ---- absolute-mode profile --------------------------------------------------


def make_best(p5, p60, p300):
    return {5: p5, 60: p60, 300: p300}


def test_absolute_mode_uses_real_weight_and_wkg():
    # 70 kg rider. threshold via ftp_w.
    profile = build_profile(
        best_power=make_best(1400, 700, 350),  # 20, 10, 5 W/kg
        ftp_w=301,  # ~4.3 W/kg -> threshold score 50
        weight_kg=70.0,
        sex="male",
        n_rides=30,
    )
    assert profile.mode == "absolute"
    by_key = {a.key: a for a in profile.anchors}
    assert by_key["neuromuscular"].w_per_kg == pytest.approx(20.0)
    assert by_key["threshold"].score == pytest.approx(50.0, abs=0.5)
    # 20 W/kg 5s is ~75/100 on the male neuromuscular table.
    assert by_key["neuromuscular"].score == pytest.approx(75.0, abs=1.0)


def test_insufficient_without_ftp():
    profile = build_profile(make_best(1400, 700, 350), ftp_w=None, weight_kg=70, sex="male")
    assert profile.mode == "insufficient"
    assert profile.rider_type is None


def test_relative_mode_hides_wkg_and_pins_threshold():
    # No weight -> relative. Threshold should sit at ~50 by construction.
    profile = build_profile(
        best_power=make_best(1400, 700, 350),
        ftp_w=280,
        weight_kg=None,
        sex="unspecified",
        n_rides=30,
    )
    assert profile.mode == "relative"
    by_key = {a.key: a for a in profile.anchors}
    assert by_key["threshold"].score == pytest.approx(50.0, abs=0.5)
    assert all(a.w_per_kg is None for a in profile.anchors)  # implied weight not exposed


# ---- classification ---------------------------------------------------------


def anchors_from_scores(**scores):
    from app.analytics.profile import ANCHORS, AnchorScore

    durs = dict(ANCHORS)
    return [AnchorScore(k, durs[k], None, None, scores.get(k)) for k in durs]


def test_classify_sprinter():
    rt = classify(
        anchors_from_scores(neuromuscular=85, anaerobic=70, vo2max=50, threshold=45),
        mode="absolute",
        n_rides=30,
    )
    assert rt.label == "Sprinter"
    assert rt.confidence > 0


def test_classify_diesel():
    rt = classify(
        anchors_from_scores(neuromuscular=35, anaerobic=42, vo2max=68, threshold=75),
        mode="absolute",
        n_rides=30,
    )
    assert (rt.label, rt.nickname) == ("Time-trialist", "diesel")


def test_classify_all_rounder():
    rt = classify(
        anchors_from_scores(neuromuscular=60, anaerobic=58, vo2max=62, threshold=59),
        mode="absolute",
        n_rides=30,
    )
    assert rt.label == "All-rounder"


def test_classify_puncheur_when_midfield_leads():
    # Punchy 1-5 min, not a pure 5 s sprinter, threshold lower.
    rt = classify(
        anchors_from_scores(neuromuscular=58, anaerobic=80, vo2max=72, threshold=50),
        mode="absolute",
        n_rides=30,
    )
    assert rt.label == "Puncheur"


def test_classify_needs_neuromuscular_and_threshold():
    assert classify(anchors_from_scores(anaerobic=70, vo2max=60), mode="absolute") is None


def test_relative_mode_lowers_confidence():
    scores = dict(neuromuscular=85, anaerobic=70, vo2max=50, threshold=45)
    abs_c = classify(anchors_from_scores(**scores), mode="absolute", n_rides=30).confidence
    rel_c = classify(anchors_from_scores(**scores), mode="relative", n_rides=30).confidence
    assert rel_c < abs_c


def test_few_rides_lowers_confidence():
    scores = dict(neuromuscular=85, anaerobic=70, vo2max=50, threshold=45)
    many = classify(anchors_from_scores(**scores), mode="absolute", n_rides=30).confidence
    few = classify(anchors_from_scores(**scores), mode="absolute", n_rides=2).confidence
    assert few < many


def test_classify_at_tilt_boundary_is_balanced_or_typed():
    # Spread exactly at the balanced band edge stays all-rounder.
    rt = classify(
        anchors_from_scores(
            neuromuscular=56, anaerobic=50, vo2max=50, threshold=44 + BALANCED_SPREAD
        ),
        mode="absolute",
        n_rides=30,
    )
    assert rt.label == "All-rounder"


def test_classify_mild_tilt_falls_back_to_top_axis_puncheur():
    # spread 15 (> balanced) but |tilt| < 8 -> fallback uses the top axis (anaerobic).
    rt = classify(
        anchors_from_scores(neuromuscular=55, anaerobic=70, vo2max=68, threshold=58),
        mode="absolute",
        n_rides=30,
    )
    assert rt.label == "Puncheur"


def test_classify_mild_tilt_falls_back_to_top_axis_diesel():
    # spread 16, |tilt| < 8, threshold is the top axis -> Diesel via fallback.
    rt = classify(
        anchors_from_scores(neuromuscular=58, anaerobic=72, vo2max=64, threshold=74),
        mode="absolute",
        n_rides=30,
    )
    assert (rt.label, rt.nickname) == ("Time-trialist", "diesel")


def test_build_profile_with_missing_anchor():
    # No 5 s effort: neuromuscular anchor present but score None; type unresolved.
    profile = build_profile(
        best_power={60: 600, 300: 340},  # no 5 s
        ftp_w=280,
        weight_kg=70.0,
        sex="male",
        n_rides=30,
    )
    by_key = {a.key: a for a in profile.anchors}
    assert by_key["neuromuscular"].watts is None
    assert by_key["neuromuscular"].score is None
    assert profile.rider_type is None  # classify needs the neuromuscular axis
