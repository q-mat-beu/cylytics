# cylytics

> 🤖 This project was vibe coded with [Claude Code](https://claude.com/claude-code).

A local cycling performance dashboard that syncs your rides from Garmin Connect and
computes the metrics that matter: **estimated FTP** (Critical Power model + 20-min rule),
**threshold heart rate**, **most efficient pedaling cadence**, power duration curves,
and training load (CTL/ATL/TSB). All data stays on your machine in SQLite.

The UI has three views:

- **Rides** — browse rides with route sparklines + key numbers; open one for the full stat
  block, the **GPS route on a map**, the streams chart, and the per-ride power curve.
- **Performance** — eFTP/W′/LTHR/form stat cards plus the analytics charts.
- **Rider profile** — power-profile radar + rider-type classification (Sprinter/Puncheur/
  All-rounder/Diesel).

See [DESIGN.md](DESIGN.md) for architecture and the analytics formulas.

## Prerequisites

- Python ≥ 3.12 with [uv](https://docs.astral.sh/uv/)
- Node ≥ 20
- A Garmin Connect account (rides with power, HR and cadence for the full metric suite)

## Setup

```bash
# Backend
cd backend
uv sync
uv run python -m app.garmin.login   # one-time Garmin login (prompts for MFA if enabled)
uv run uvicorn app.main:app --reload --port 8000

# Frontend (second terminal)
cd frontend
npm install
npm run dev                          # http://localhost:5173
```

Open the dashboard and hit **Sync Garmin**. The first sync downloads the FIT file for
every cycling activity (up to 1000); subsequent syncs are incremental.

### Try it without Garmin

```bash
cd backend
uv run python scripts/seed_demo.py --days 120   # synthetic training history
uv run uvicorn app.main:app --port 8000
```

### GPS backfill

Rides synced before GPS capture (or any time route data looks missing) can be backfilled
from the cached FIT files in `data/fit/` — no Garmin re-download:

```bash
cd backend && uv run python scripts/backfill_gps.py   # add --force to reprocess all
```

## Tests

```bash
cd backend && uv run pytest      # 83 tests: analytics (known ground truth), FIT parsing, sync, profile, API
cd frontend && npm test          # 22 tests: formatting, chart data mapping, components, rider profile
```

## Code hygiene

A top-level `Makefile` runs linting, formatting and tests across both halves:

```bash
make lint       # ruff check + ruff format --check (backend); eslint + prettier --check (frontend)
make format     # ruff --fix + ruff format (backend); prettier --write (frontend)
make test       # pytest + vitest
make coverage   # both suites with coverage, enforcing thresholds
make check      # lint + frontend typecheck + test  (run this in CI)
```

- **Backend**: [Ruff](https://docs.astral.sh/ruff/) for both linting and formatting (config in
  `backend/pyproject.toml`); it covers pyflakes, isort, pyupgrade and bugbear rules.
- **Frontend**: ESLint (typescript-eslint + react-hooks) for linting and Prettier for
  formatting; `eslint-config-prettier` keeps the two from fighting.

### Coverage

`make coverage` runs both suites with coverage and fails if it drops below the configured
thresholds. Current state: **backend ~97%** (pytest-cov, `fail_under=90`), **frontend ~92%
statements** (vitest v8, thresholds in `vite.config.ts`). The frontend chart components are
largely declarative Recharts JSX that jsdom can't render, which caps their line coverage;
the data-shaping logic, API client, and app flows are fully covered.

## Notes

- **Units are metric**: km, km/h, m, W, bpm.
- Garmin access uses the unofficial `garminconnect` library; OAuth tokens are saved to
  `~/.garminconnect/` by the login step and refresh automatically. If Garmin changes
  their API, only `backend/app/garmin/client.py` needs touching. (Override the token
  location with `CYLYTICS_TOKENSTORE`.)
- Always run backend commands through `uv run` (or activate the venv with
  `source backend/.venv/bin/activate` first). Plain `python -m app.garmin.login` uses
  system Python, which doesn't have the dependencies installed and will fail with
  `ModuleNotFoundError`.
- FTP/LTHR estimates need hard efforts in your ride history (3–20 min near-maximal).
  If the CP model lacks distinct maximal efforts it falls back to 95% of your best
  20-min power; you can also set a manual override via `PUT /api/settings`.
- The **rider profile** scores your power across four anchors and classifies your type
  (Sprinter / Puncheur / All-rounder / Diesel). Weight and sex enable absolute W/kg
  scoring; sync **auto-imports them from your Garmin profile** if unset, and never
  overwrites values you've entered manually (in the profile panel or via `PUT /api/settings`).
- Data lives in `backend/data/` (SQLite DB + raw FIT files). Set `CYLYTICS_DATA_DIR`
  to relocate it.
