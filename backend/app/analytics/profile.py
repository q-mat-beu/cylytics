"""Rider profile: 0-100 scores across four power anchors + rider-type classification.

Pure functions over precomputed best-effort power and an FTP estimate. The four
anchors each probe a different energy system; the *shape* of the scores yields the
rider type. See DESIGN.md for the model. All thresholds are module constants so the
classifier is deterministic and unit-testable.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.analytics.profile_tables import table_for

# (key, anchor duration in seconds). threshold uses the FTP estimate, not a raw best.
ANCHORS: tuple[tuple[str, int | None], ...] = (
    ("neuromuscular", 5),
    ("anaerobic", 60),
    ("vo2max", 300),
    ("threshold", None),
)
ANCHOR_LABELS = {
    "neuromuscular": "5 s sprint",
    "anaerobic": "1 min",
    "vo2max": "5 min",
    "threshold": "threshold",
}

# Classification tuning (score points).
BALANCED_SPREAD = 12.0  # max-min below this => no standout => all-rounder
TILT_THRESH = 8.0  # |sprint - endurance| above this => a clear lean


@dataclass
class AnchorScore:
    key: str
    duration_s: int | None
    watts: float | None
    w_per_kg: float | None  # None in relative mode (implied weight is not real)
    score: float | None


@dataclass
class RiderType:
    label: str
    nickname: str
    confidence: float  # 0-1
    rationale: str


@dataclass
class RiderProfile:
    mode: str  # 'absolute' | 'relative' | 'insufficient'
    sex: str
    weight_kg: float | None
    anchors: list[AnchorScore]
    rider_type: RiderType | None


def score_wkg(w_per_kg: float, breakpoints: list[tuple[float, float]]) -> float:
    """Piecewise-linear W/kg -> score, clamped to the table's [first, last] scores."""
    if w_per_kg <= breakpoints[0][0]:
        return float(breakpoints[0][1])
    if w_per_kg >= breakpoints[-1][0]:
        return float(breakpoints[-1][1])
    for (w0, s0), (w1, s1) in zip(breakpoints, breakpoints[1:], strict=False):
        if w0 <= w_per_kg <= w1:
            return float(s0 + (s1 - s0) * (w_per_kg - w0) / (w1 - w0))
    return float(breakpoints[-1][1])  # unreachable; satisfies type checker


def wkg_for_score(score: float, breakpoints: list[tuple[float, float]]) -> float:
    """Inverse of score_wkg: the W/kg that yields `score`."""
    for (w0, s0), (w1, s1) in zip(breakpoints, breakpoints[1:], strict=False):
        if s0 <= score <= s1:
            if s1 == s0:
                return w0
            return w0 + (w1 - w0) * (score - s0) / (s1 - s0)
    return breakpoints[-1][0]


def _mean(values: list[float]) -> float | None:
    present = [v for v in values if v is not None]
    return sum(present) / len(present) if present else None


def build_profile(
    best_power: dict[int, float],
    ftp_w: float | None,
    weight_kg: float | None,
    sex: str,
    n_rides: int = 0,
) -> RiderProfile:
    """Assemble the rider profile from anchor power and an FTP estimate."""
    watts = {
        "neuromuscular": best_power.get(5),
        "anaerobic": best_power.get(60),
        "vo2max": best_power.get(300),
        "threshold": ftp_w,
    }

    # Without a threshold (FTP) anchor we can't set the absolute scale or the
    # implied weight, so no meaningful profile is possible.
    if not ftp_w:
        anchors = [
            AnchorScore(key, dur, round(watts[key], 1) if watts[key] else None, None, None)
            for key, dur in ANCHORS
        ]
        return RiderProfile("insufficient", sex, weight_kg, anchors, None)

    table = table_for(sex)
    if weight_kg and sex in ("male", "female"):
        mode = "absolute"
        weight = weight_kg
    else:
        mode = "relative"
        # Implied weight pins the threshold axis at score 50 (the rider's own
        # aerobic baseline) and scores the explosive axes relative to it.
        weight = ftp_w / wkg_for_score(50.0, table["threshold"])

    anchors: list[AnchorScore] = []
    for key, dur in ANCHORS:
        w = watts[key]
        if w is None:
            anchors.append(AnchorScore(key, dur, None, None, None))
            continue
        wkg = w / weight
        score = round(score_wkg(wkg, table[key]), 1)
        anchors.append(
            AnchorScore(
                key,
                dur,
                round(w, 1),
                round(wkg, 2) if mode == "absolute" else None,
                score,
            )
        )

    rider_type = classify(anchors, mode=mode, n_rides=n_rides)
    return RiderProfile(mode, sex, weight_kg, anchors, rider_type)


def classify(anchors: list[AnchorScore], mode: str, n_rides: int = 0) -> RiderType | None:
    """Rider type from the shape of the anchor scores. Returns None if too sparse."""
    scores = {a.key: a.score for a in anchors if a.score is not None}
    if len(scores) < 2 or "neuromuscular" not in scores or "threshold" not in scores:
        return None

    sprint = _mean([scores.get("neuromuscular"), scores.get("anaerobic")])
    endur = _mean([scores.get("vo2max"), scores.get("threshold")])
    tilt = sprint - endur
    spread = max(scores.values()) - min(scores.values())
    top_axis = max(scores, key=lambda k: scores[k])

    if spread <= BALANCED_SPREAD:
        label, nick = "All-rounder", "all-rounder"
        strength = max(0.0, 1.0 - spread / (2 * BALANCED_SPREAD))
    elif tilt >= TILT_THRESH:
        if top_axis == "neuromuscular":
            label, nick = "Sprinter", "sprinter"
        else:
            label, nick = "Puncheur", "puncheur"
        strength = min(1.0, tilt / 20.0)
    elif tilt <= -TILT_THRESH:
        label, nick = "Time-trialist", "diesel"
        strength = min(1.0, -tilt / 20.0)
    else:
        # Mild tilt but a real standout: decide by which axis leads.
        if top_axis in ("neuromuscular", "anaerobic"):
            label, nick = "Puncheur", "puncheur"
        else:
            label, nick = "Time-trialist", "diesel"
        strength = min(1.0, spread / 24.0)

    # Confidence blends how pronounced the type is with data completeness.
    completeness = (len(scores) / 4.0) * min(1.0, n_rides / 10.0 if n_rides else 1.0)
    if mode == "relative":
        completeness *= 0.8
    confidence = round(max(0.0, min(1.0, strength)) * completeness, 2)

    top_label = ANCHOR_LABELS[top_axis]
    if label == "All-rounder":
        rationale = (
            f"Scores are even across all axes (spread {spread:.0f} pts) — no standout system."
        )
    else:
        lean = "explosive" if tilt > 0 else "aerobic"
        rationale = (
            f"{top_label.capitalize()} is your strongest axis "
            f"({scores[top_axis]:.0f}/100); {lean}-leaning (tilt {tilt:+.0f} pts)."
        )
    return RiderType(label=label, nickname=nick, confidence=confidence, rationale=rationale)
