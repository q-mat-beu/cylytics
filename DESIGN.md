# cylytics — Personal Cycling Performance Dashboard

A local-first dashboard that syncs cycling activities from Garmin Connect and focuses
purely on **performance analytics**: FTP estimation, threshold heart rate, cadence
efficiency, power curves, and training load — the metrics Strava hides behind a
subscription, computed transparently from your own data.

## Goals

- Sync rides (with full-resolution power/HR/cadence streams) from Garmin Connect.
- Estimate **FTP** from ride data via the Critical Power model and 20-min best efforts,
  tracked over time — no formal FTP test required.
- Estimate **threshold heart rate (LTHR)** from sustained hard efforts.
- Find the **most efficient pedaling cadence** (lowest cardiac cost per watt).
- Show **power duration curves** (mean-maximal power) per ride and over rolling windows.
- Track **training load** (TSS, CTL/ATL/TSB performance management chart) and
  **aerobic fitness trends** (Efficiency Factor, decoupling).
- Build a **rider profile**: 0–100 performance scores across neuromuscular, anaerobic,
  VO2max and threshold power, and **classify rider type** (Sprinter, Puncheur,
  All-rounder, Diesel/Time-trialist) from the shape of those scores.
- **Browse rides** in a dedicated view with per-ride numbers and the **GPS route on a map**.
- All data stays local (SQLite). Single user, no auth layer.

## Non-goals (v1)

- Running / other sports (cycling only).
- Social features, segments, route planning / editing (we *display* the recorded route,
  but don't build or match segments).
- Writing anything back to Garmin.
- Multi-user support or cloud deployment.

## Architecture

```
┌─────────────────────────┐        ┌──────────────────────────────┐
│  Frontend (React + TS)  │  HTTP  │  Backend (Python / FastAPI)  │
│  Vite, Recharts         │ ─────► │                              │
│  Dashboard, charts      │        │  api/      REST endpoints    │
└─────────────────────────┘        │  garmin/   sync + FIT parse  │
                                   │  analytics/ pure functions   │
                                   │  db.py     SQLAlchemy/SQLite │
                                   └──────────┬───────────────────┘
                                              │
                              ┌───────────────┴───────────┐
                              │ Garmin Connect (garminconnect) │
                              │ SQLite file  (cylytics.db)│
                              │ FIT cache    (data/fit/)  │
                              └───────────────────────────┘
```

### Technology choices

| Concern | Choice | Why |
|---|---|---|
| Garmin access | `garminconnect` (>= 0.3) | Most mature unofficial client; handles SSO/MFA, token persistence (`~/.garminconnect/`), activity list + original-FIT download. |
| Stream parsing | `fitdecode` | Full-resolution (1 Hz) records from original FIT files; far richer than Garmin's sampled JSON details. |
| Backend | FastAPI + SQLAlchemy + SQLite | Async-friendly, typed, trivial local deployment. SQLite is plenty for one athlete's history. |
| Numerics | numpy / pandas / scipy | Rolling mean-maximal computation, EWMA, least-squares CP fit. |
| Frontend | React 18 + TypeScript + Vite | Fast dev loop, typed API client. |
| Routing | `react-router-dom` | Three top-level views with a deep-linkable ride detail (`/rides/:id`). |
| Charts | Recharts | Declarative, good enough for line/scatter/area; no canvas tuning needed at our data sizes (we downsample streams server-side). |
| Maps | Leaflet + `react-leaflet` + OSM tiles | Mature, lightweight raster maps for the ride-detail route. The rides list uses tile-free inline SVG sparklines instead (offline, no map instances). |
| Backend tests | pytest | Analytics are pure functions over arrays — ideal unit-test targets with synthetic streams. |
| Frontend tests | Vitest + React Testing Library | Component + formatting logic tests. |

### Why a Python backend at all (vs. pure SPA)?

The unofficial Garmin ecosystem is Python-first, FIT parsing and signal processing are
dramatically easier with numpy/pandas, and keeping Garmin credentials/tokens out of the
browser is cleaner. The frontend stays a thin presentation layer.

## Data model (SQLite)

```
athlete_settings   id, ftp_override REAL?, lthr_override REAL?, weight_kg REAL?,
                   sex TEXT ('male'|'female'|'unspecified')  -- for profile reference tables
activities         id (garmin id) PK, start_time_utc, name, duration_s, distance_km,
                   avg_power, normalized_power, avg_hr, max_hr, avg_cadence,
                   avg_speed_kmh, elevation_gain_m, fit_path, synced_at,
                   has_gps BOOL, route_preview TEXT  -- JSON ~40-point polyline for lists
streams            activity_id FK, t_offset_s, power_w, hr_bpm, cadence_rpm,
                   speed_kmh, altitude_m, lat REAL?, lon REAL?   -- 1 Hz rows
```

Units are metric throughout: speed km/h, distance km (converted from FIT-native m/s and
m at parse time), elevation m, weight kg.

```
best_efforts       activity_id FK, duration_s, max_avg_power_w, max_avg_hr_bpm
                   -- precomputed mean-maximal values at canonical durations
ftp_history        date, ftp_w, method ('cp_model' | 'p20' | 'override')
profile_snapshots  date, rider_type, neuromuscular, anaerobic, vo2max, threshold
                   -- OPTIONAL (fast-follow): one row per recompute, to trend
                   -- rider type / scores across a season. v1 derives on demand.
```

`best_efforts` is the key denormalization: mean-maximal power/HR at canonical durations
(1s, 5s, 15s, 30s, 1m, 3m, 5m, 8m, 12m, 20m, 30m, 60m) is computed once at sync time,
so dashboard queries never touch raw streams.

## Analytics (the core of the project)

All analytics are **pure functions** in `backend/app/analytics/`, taking numpy arrays /
lists of dataclasses and returning dataclasses. No DB or I/O inside — this is what makes
them rigorously testable.

### Power fundamentals (`analytics/power.py`)
- **Mean-maximal power (MMP)**: for each duration `d`, the max rolling-mean power over
  any window of length `d`. Computed per ride; aggregated as elementwise max over a
  date window for the power-duration curve.
- **Normalized Power (NP)**: 30 s rolling average → 4th power → mean → 4th root.
  Falls back to average power for rides < 30 s.

### FTP estimation (`analytics/ftp.py`)
Two estimators, both shown to the user with their inputs:
1. **20-minute rule**: `FTP ≈ 0.95 × best 20-min power` over the lookback window
   (default 90 days).
2. **Critical Power model** (2-parameter hyperbolic): `P(t) = CP + W′/t`.
   Fit via linear regression of work vs. time (`W = CP·t + W′`) using best efforts at
   3, 5, 8, 12, and 20 min (only durations actually attained near-maximally — efforts
   are filtered to those ≥ 90% of the all-window best at adjacent durations to avoid
   fitting easy-ride data). CP ≈ FTP; W′ reported as anaerobic capacity.

The dashboard plots **eFTP over time**: the estimate recomputed on each ride date using
its trailing 90-day window — this is the FTP extrapolation/trend graph.

### Threshold HR (`analytics/hr.py`)
- **LTHR estimate**: 95% of the best 20-min average HR across the lookback window,
  cross-checked against average HR during the rides that produced the top power efforts.
- **Efficiency Factor (EF)**: NP / avg HR per ride, trended over time for steady rides
  (rising EF at same HR = aerobic fitness gain).
- **Aerobic decoupling (Pw:HR)**: split steady portions in half, compare power/HR ratio
  drift between halves; < 5% indicates good aerobic durability.

### Cadence efficiency (`analytics/cadence.py`)
For samples in a steady aerobic power band (default 65–90% FTP, configurable):
bin by cadence (5 rpm bins, 60–110 rpm), compute mean **HR per watt** per bin
(cardiac cost). The bin minimizing HR/watt — with a minimum sample-count threshold —
is the estimated most-efficient cadence. Plotted as cost-vs-cadence curve with sample
density, plus a power-output-by-cadence distribution.

### Training load (`analytics/load.py`)
- `IF = NP / FTP`, `TSS = duration_s × NP × IF / (FTP × 3600) × 100`.
- **CTL** (fitness): 42-day EWMA of daily TSS; **ATL** (fatigue): 7-day EWMA;
  **TSB** (form): CTL − ATL. Classic performance management chart.

### Rider profile & classification (`analytics/profile.py`)

Implements the **Coggan power-profiling** approach: characterise the rider by four
"anchor" durations, each probing a different energy system, then read the rider's type
from the *shape* of those scores. All inputs already exist in the app — no new sync work.

**The four anchors** (best W/kg over the lookback window):

| Score axis | Anchor | Energy system | Source in app |
|---|---|---|---|
| **Neuromuscular** | 5 s power | ATP-PCr (raw sprint) | `best_efforts[5]` |
| **Anaerobic** | 1 min power | anaerobic glycolysis | `best_efforts[60]` |
| **VO2max** | 5 min power | maximal aerobic | `best_efforts[300]` |
| **Threshold** | FTP (~60 min) | sustained aerobic ("diesel") | FTP estimator (CP) |

Threshold uses the **FTP estimate** rather than the raw 60-min best because most rides
never contain a true maximal hour; CP is the robust stand-in. W′ (from the CP model)
is reported alongside the anaerobic axis as an independent cross-check.

**Scoring (0–100).** Each anchor's W/kg is mapped through a **sex-specific reference
table** by piecewise-linear interpolation, clamped to [0, 100]. The table breakpoints
come from the published Coggan power-profile chart (Untrained → World-class); they live
in `profile_tables.py` as plain constants so they are easy to inspect and adjust.
Representative men's endpoints (illustrative — exact intermediate breakpoints in the
table):

```
            5 s      1 min    5 min    FTP        (W/kg)
score   0   ~8.0     ~4.7     ~2.9     ~2.3       (untrained)
score 100   ~24.0    ~11.5    ~7.6     ~6.6       (world class)
```

**Two modes**, chosen automatically:
- **Absolute** (weight *and* sex set): scores reflect true standing vs. the population;
  both the radar magnitudes and the classification are meaningful in absolute terms.
- **Relative** (weight or sex unset): true W/kg is unknown, so we use an **implied
  weight** = `FTP_watts / (W/kg that scores 50 on the threshold table)`. This pins the
  threshold axis at ~50 (the rider's own aerobic baseline) and scores the explosive axes
  *relative to a typical rider of the same threshold* — exactly the question rider-typing
  asks, and independent of the unknown true weight. The radar then shows **shape** rather
  than absolute standing; W/kg is hidden and scores are labelled relative. Weight (and
  sex) can optionally be auto-populated from the Garmin user profile during sync.

**Classification** is a pure, rule-based function over the four scores — deterministic
and unit-testable, no ML:

```
sprint_score = mean(neuromuscular, anaerobic)
endur_score  = mean(vo2max, threshold)
tilt         = sprint_score − endur_score   # + = explosive, − = enduring
spread       = max(scores) − min(scores)
top_axis     = argmax of the four scores

All-rounder  : spread ≤ BALANCED_SPREAD            (flat profile, no standout)
Sprinter     : tilt ≥  TILT_THRESH and top_axis == neuromuscular
Puncheur     : tilt ≥  TILT_THRESH and top_axis is anaerobic/vo2max (not 5 s)
                 (punchy; colloquially "pursuiter")
Diesel / TT  : tilt ≤ −TILT_THRESH                 (aerobic-leaning)
(mild tilt)  : fall back to top_axis — short axes → Puncheur, long → Diesel
```

The result carries a **confidence** in [0, 1] derived from (a) the magnitude of the
dominant gap and (b) data completeness — how many anchors are present, ride count in the
window, and whether weight/sex are set — plus a one-line plain-language **rationale**
(e.g. "5 s power in the top 10% but threshold mid-pack → explosive sprinter"). A
*Climber* refinement (elite threshold W/kg combined with low body mass) is noted as a
future variant; v1 ships the four types above.

## GPS & route maps

FIT `record` messages carry `position_lat` / `position_long` in **semicircles**; we convert
to degrees at parse time (`deg = semicircles × 180 / 2³¹`) and store `lat` / `lon` on each
stream row. Two derived fields live on the activity so list views never touch stream rows:

- `has_gps` — whether the ride recorded any positions (indoor / virtual rides don't).
- `route_preview` — a compact ~40-point downsampled polyline (even-stride), stored as JSON
  and precomputed at sync, so the rides list can draw route sparklines cheaply.

**Backfill**: rides synced before this change still have their original FIT files cached in
`data/fit/`, so a one-off `scripts/backfill_gps.py` re-parses them to populate `lat`/`lon`,
`has_gps` and `route_preview` — no re-download from Garmin needed. New `lat`/`lon` columns
are added by the same lightweight startup migration used for `sex`.

**Rendering**: the rides list draws an inline **SVG sparkline** from `route_preview` (no map
tiles, fully offline). The ride-detail page renders the full route with **Leaflet +
react-leaflet** on OpenStreetMap tiles (start/end markers, auto-fit bounds). The detail
polyline is downsampled to ~1000 points server-side. GPS-less rides show a placeholder.

## REST API

```
POST /api/sync                  trigger Garmin sync (incremental; returns counts)
GET  /api/sync/status           last sync time, auth state
GET  /api/activities            list (paged, summary fields + has_gps + route_preview)
GET  /api/activities/{id}       detail + downsampled streams + route polyline + bounds + per-ride MMP
GET  /api/analytics/ftp         current estimates (both methods) + eFTP time series
GET  /api/analytics/power-curve ?window=90d  aggregated MMP curve (+ comparison window)
GET  /api/analytics/lthr        LTHR estimate + EF trend + decoupling per ride
GET  /api/analytics/cadence     efficiency-by-cadence-bin curve
GET  /api/analytics/load        daily TSS + CTL/ATL/TSB series
GET  /api/analytics/profile     ?window=90  4 anchor scores + W/kg + rider type
GET/PUT /api/settings           FTP/LTHR overrides, weight, sex, power band config
```

`/api/analytics/profile` returns `{ mode, sex, weight_kg, window_days, anchors: [{key,
duration_s, watts, w_per_kg, score}×4], rider_type: { label, nickname, confidence,
rationale } }`.

Garmin login is a one-time CLI step (`python -m app.garmin.login`) because Garmin may
prompt for MFA; tokens persist in `~/.garminconnect/` and the server reuses them.

## UI — three-view app (Strava-dark aesthetic)

A client-side router (`react-router-dom`) splits the app into three top-level views behind a
persistent slim **header** (brand, **Sync Garmin** button + status, nav tabs). Routes:

- `/rides` (default) — ride browser
- `/rides/:id` — ride detail
- `/performance` — performance analytics
- `/profile` — rider profile

### View 1 — Rides (`/rides`)
A list of rides, newest first. Each row is a **preview card**: date + name, an inline
**route sparkline** (SVG mini-map from `route_preview`, offline), and headline numbers
(distance, moving time, avg speed, NP, IF, TSS, avg HR). Rides without GPS show a placeholder
in place of the sparkline. Clicking a row opens the ride detail.

### View 1b — Ride detail (`/rides/:id`)
- **Header stats**: duration, distance, elevation gain, avg & normalized power, IF, TSS,
  avg/max HR, avg cadence, avg speed, aerobic decoupling.
- **Map**: the GPS route on an interactive Leaflet/OSM map with start & end markers,
  auto-fitted to the route bounds (placeholder if the ride has no GPS).
- **Streams chart**: power / HR / cadence / speed over time (downsampled, shared x-axis).
- **Per-ride power curve**: this ride's mean-maximal power vs. the rider's all-time bests.

### View 2 — Performance (`/performance`)
The hero **stat cards** (eFTP + method/confidence, W′, LTHR, form/TSB) above the analytics
panels: FTP trend (eFTP over time), power-duration curve (windowed overlay, log-x), cadence
efficiency (HR-per-watt by cadence bin), fitness & freshness (CTL/ATL/TSB + daily TSS), and
EF trend + decoupling scatter.

### View 3 — Rider profile (`/profile`)
The 4-axis **radar** (neuromuscular / anaerobic / VO2max / threshold, 0–100), the large
**rider-type badge** ("Diesel", "Sprinter", …), per-axis W/kg, the one-line rationale, the
relative-mode notice, and the weight/sex editor.

The existing chart components are reused unchanged; this redesign is mostly a routing shell,
the new Rides/Ride-detail views, and the route map/sparkline components.

## Implementation phases

| Phase | Deliverable | Tests |
|---|---|---|
| **1. Backend foundation** | Project scaffold, DB schema, FIT parsing → streams, Garmin client wrapper + login CLI, incremental sync, activities API | FIT parsing against a synthetic FIT fixture; sync upsert logic with a faked Garmin client; API smoke tests |
| **2. Analytics engine** | power.py, ftp.py, hr.py, cadence.py, load.py + analytics API endpoints | Heavy unit coverage with synthetic streams where ground truth is known analytically (e.g., constant-power ride ⇒ NP = avg; constructed efforts ⇒ exact CP/W′ recovery; EWMA closed-form checks) |
| **3. Dashboard UI** | Vite/React app: stat cards, FTP trend, power curve, cadence, PMC, activity list | Vitest: formatting utils, API client mapping, key component rendering with mocked data |
| **4. Integration & polish** | Ride detail page, settings page, sync UX (progress/errors), README, run scripts | End-to-end smoke: seeded DB → API → UI render |
| **5. Rider profile** | `analytics/profile.py` + `profile_tables.py`, `sex` setting, `/api/analytics/profile`; UI radar + rider-type badge | Pure-function tests: monotonic/clamped scoring, interpolation at known W/kg, classification of synthetic score vectors (pure-sprinter → Sprinter, flat → All-rounder, high-threshold/low-sprint → Diesel, high 1–5 min → Puncheur), boundary cases, relative-mode normalization when weight absent |
| **6. GPS & maps (data)** | `lat`/`lon` capture in FIT parse (semicircle→degree), `streams.lat/lon` + `activities.has_gps/route_preview` (+ migration), route downsampling, `scripts/backfill_gps.py`, list/detail API additions | Pure-fn tests: semicircle→degree conversion, even-stride downsample to N points, preview built from records; backfill against a cached FIT; API returns route + bounds + preview; GPS-less ride yields `has_gps=false` and no route |
| **7. Three-view UI** | `react-router-dom` shell + nav header; Rides list with SVG route sparklines; Ride detail with Leaflet map + streams chart + per-ride power curve; Performance view; Profile view | Vitest: router renders each route; nav switches views; rides list renders previews + GPS-less placeholder; sparkline path generation from a polyline; ride detail renders stats + map (mocked) from fixture |

## Risks

- **Unofficial API breakage**: `garminconnect` tracks Garmin changes actively; the sync layer is
  isolated behind `garmin/client.py` so a swap (or FIT-file-drop fallback) is contained.
- **Sparse maximal efforts**: CP fit degrades if the athlete never rides hard at 3–20 min
  durations. Mitigation: filter + confidence reporting, and the 20-min rule as fallback.
- **Stream volume**: ~3,600 rows/hour/ride. SQLite handles millions of rows fine; streams
  are only read for ride detail and (once) at sync-time analytics. The rides list avoids
  stream reads entirely by using the precomputed `route_preview`.
- **Map tiles need network**: OpenStreetMap tiles load from the internet, so offline the
  detail map is blank (the route polyline still draws over it). Isolated to one component;
  swappable for MapLibre / self-hosted tiles later. The rides-list sparklines are tile-free
  and always work.
- **GPS backfill depends on cached FIT files**: rides whose `data/fit/` file was deleted
  can't be backfilled and stay map-less until re-synced. Indoor/virtual rides legitimately
  have no GPS and render a placeholder everywhere.
- **Profile validity depends on weight/sex**: absolute scores need both; without them the
  app falls back to relative (shape-only) profiling and says so. Reference tables are
  population estimates from the Coggan chart, so absolute scores are approximate — they
  are presented as a profile shape, not a ranking. Classification also degrades if the
  rider never produces near-maximal efforts at an anchor duration (e.g. never sprints):
  that axis reads low and skews the type, so confidence is lowered when anchors are sparse.
