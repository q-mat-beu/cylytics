import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '../api/client';
import type { ActivityDetail } from '../api/types';
import { RideDetail } from './RideDetail';

vi.mock('../api/client', () => ({ api: { activity: vi.fn() } }));
// Leaflet can't render in jsdom; stub the map to a marker we can assert on.
vi.mock('../components/RouteMap', () => ({
  RouteMap: ({ route }: { route: unknown[] }) => <div data-testid="map">map:{route.length}</div>,
}));

const mocked = vi.mocked(api);

const detail: ActivityDetail = {
  id: 7,
  start_time_utc: '2026-05-01T09:00:00',
  name: 'Morning Loop',
  duration_s: 3600,
  distance_km: 32.5,
  elevation_gain_m: 305,
  avg_power: 200,
  normalized_power: 215,
  avg_hr: 142,
  max_hr: 175,
  avg_cadence: 86,
  avg_speed_kmh: 30.1,
  decoupling_pct: 4.2,
  has_gps: true,
  route_preview: null,
  streams: [{ t: 0, power_w: 200, hr_bpm: 140, cadence_rpm: 86, speed_kmh: 30, altitude_m: 100 }],
  route: [
    [50.0, 8.0],
    [50.1, 8.1],
  ],
  bounds: [
    [50.0, 8.0],
    [50.1, 8.1],
  ],
  best_efforts: [{ duration_s: 300, power_w: 280, hr_bpm: 165 }],
};

beforeEach(() => vi.clearAllMocks());

function renderDetail() {
  mocked.activity.mockResolvedValue(detail);
  return render(
    <MemoryRouter initialEntries={['/rides/7']}>
      <Routes>
        <Route path="/rides/:id" element={<RideDetail />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('RideDetail', () => {
  it('shows ride metrics and the route map', async () => {
    renderDetail();
    expect(await screen.findByText('Morning Loop')).toBeInTheDocument();
    expect(screen.getByText('32.5 km')).toBeInTheDocument();
    expect(screen.getByText('215 W')).toBeInTheDocument(); // NP
    expect(screen.getByText('305 m')).toBeInTheDocument(); // elevation
    expect(screen.getByTestId('map')).toHaveTextContent('map:2');
  });

  it('requests the ride by id from the route param', async () => {
    renderDetail();
    await screen.findByText('Morning Loop');
    expect(mocked.activity).toHaveBeenCalledWith(7);
  });
});
