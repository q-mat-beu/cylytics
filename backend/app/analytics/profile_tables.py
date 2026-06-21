"""Power-profile reference tables (W/kg -> 0-100 score) per sex.

Breakpoints are `(w_per_kg, score)` pairs, ascending, interpolated linearly and
clamped to [0, 100]. Values are illustrative anchors derived from the published
Coggan power-profile chart (untrained -> world class) and are deliberately kept
as plain editable constants — they are population estimates, not gospel. Tune
them here without touching any logic.

Anchor keys map to durations: neuromuscular = 5 s, anaerobic = 1 min,
vo2max = 5 min, threshold = FTP (~60 min).
"""

from __future__ import annotations

ReferenceTable = dict[str, list[tuple[float, float]]]

MALE: ReferenceTable = {
    "neuromuscular": [(8.0, 0), (12.3, 25), (16.0, 50), (20.0, 75), (24.0, 100)],
    "anaerobic": [(4.7, 0), (6.5, 25), (8.2, 50), (9.8, 75), (11.5, 100)],
    "vo2max": [(2.9, 0), (4.0, 25), (5.1, 50), (6.4, 75), (7.6, 100)],
    "threshold": [(2.3, 0), (3.3, 25), (4.3, 50), (5.4, 75), (6.6, 100)],
}

FEMALE: ReferenceTable = {
    "neuromuscular": [(6.5, 0), (10.0, 25), (13.0, 50), (16.5, 75), (20.0, 100)],
    "anaerobic": [(3.8, 0), (5.2, 25), (6.6, 50), (8.0, 75), (9.3, 100)],
    "vo2max": [(2.5, 0), (3.4, 25), (4.3, 50), (5.3, 75), (6.3, 100)],
    "threshold": [(1.9, 0), (2.7, 25), (3.6, 50), (4.6, 75), (5.6, 100)],
}


def table_for(sex: str) -> ReferenceTable:
    """Reference table for scoring. Relative mode (sex unset) uses the male table
    only as a fixed yardstick — shape, not absolute standing, is what it reports."""
    return FEMALE if sex == "female" else MALE
