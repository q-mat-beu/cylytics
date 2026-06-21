import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';
import { api } from './api/client';

vi.mock('./api/client', () => ({
  api: {
    activities: vi.fn(),
    ftp: vi.fn(),
    powerCurve: vi.fn(),
    lthr: vi.fn(),
    cadence: vi.fn(),
    load: vi.fn(),
    profile: vi.fn(),
    sync: vi.fn(),
  },
}));

const mocked = vi.mocked(api);

beforeEach(() => {
  vi.clearAllMocks();
  mocked.activities.mockResolvedValue({
    total: 1,
    activities: [
      {
        id: 7,
        start_time_utc: '2026-05-01T09:00:00',
        name: 'Morning Loop',
        duration_s: 3600,
        distance_km: 32.5,
        elevation_gain_m: 300,
        avg_power: 200,
        normalized_power: 215,
        avg_hr: 142,
        max_hr: 175,
        avg_cadence: 86,
        avg_speed_kmh: 30.1,
        decoupling_pct: 4.2,
        has_gps: true,
        route_preview: [
          [50.0, 8.0],
          [50.1, 8.1],
        ],
      },
    ],
  });
  mocked.ftp.mockResolvedValue({
    current: {
      ftp_w: 252,
      method: 'cp_model',
      cp_w: 252,
      w_prime_j: 20500,
      p20_ftp_w: 248,
      fit_durations: [],
      r_squared: 0.99,
    },
    ftp_override: null,
    window_days: 90,
    history: [],
  });
  mocked.powerCurve.mockResolvedValue({ window_days: 90, current: [], previous: [], all_time: [] });
  mocked.lthr.mockResolvedValue({
    lthr_bpm: 160,
    best_20min_hr: 168,
    lthr_override: null,
    window_days: 90,
    ef_trend: [],
  });
  mocked.cadence.mockResolvedValue({ optimal_cadence: null, bins: [] });
  mocked.load.mockResolvedValue({ ftp_w: 252, ftp_method: 'cp_model', pmc: [] });
  mocked.profile.mockResolvedValue({
    mode: 'relative',
    sex: 'unspecified',
    weight_kg: null,
    window_days: 90,
    n_rides: 10,
    anchors: [],
    rider_type: {
      label: 'All-rounder',
      nickname: 'all-rounder',
      confidence: 0.5,
      rationale: 'Even.',
    },
  });
});

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

describe('App routing', () => {
  it('defaults to the Rides view and lists rides', async () => {
    renderAt('/');
    expect(await screen.findByText('Morning Loop')).toBeInTheDocument();
    expect(screen.getByText('32.5 km')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Rides' })).toBeInTheDocument();
  });

  it('navigates to Performance and shows stat cards', async () => {
    renderAt('/');
    await screen.findByText('Morning Loop');
    await userEvent.click(screen.getByRole('link', { name: 'Performance' }));
    expect(await screen.findByText('Estimated FTP')).toBeInTheDocument();
    expect(screen.getByText('252 W')).toBeInTheDocument();
  });

  it('renders the Profile view at /profile', async () => {
    renderAt('/profile');
    expect(await screen.findByText('All-rounder')).toBeInTheDocument();
  });

  it('runs a sync and shows the result message', async () => {
    mocked.sync.mockResolvedValue({
      fetched: 3,
      added: 2,
      skipped: 1,
      errors: [],
      profile_applied: {},
    });
    renderAt('/rides');
    await screen.findByText('Morning Loop');
    await userEvent.click(screen.getByRole('button', { name: /Sync Garmin/ }));
    expect(await screen.findByText(/2 new rides/)).toBeInTheDocument();
  });
});
