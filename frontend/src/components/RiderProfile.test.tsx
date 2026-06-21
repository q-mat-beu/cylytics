import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { api } from '../api/client';
import type { ProfileResponse } from '../api/types';
import { RiderProfile } from './RiderProfile';

vi.mock('../api/client', () => ({ api: { updateSettings: vi.fn() } }));

const absolute: ProfileResponse = {
  mode: 'absolute',
  sex: 'male',
  weight_kg: 72,
  window_days: 90,
  n_rides: 40,
  anchors: [
    { key: 'neuromuscular', duration_s: 5, watts: 1300, w_per_kg: 18.1, score: 70 },
    { key: 'anaerobic', duration_s: 60, watts: 620, w_per_kg: 8.6, score: 58 },
    { key: 'vo2max', duration_s: 300, watts: 350, w_per_kg: 4.9, score: 47 },
    { key: 'threshold', duration_s: null, watts: 290, w_per_kg: 4.0, score: 42 },
  ],
  rider_type: {
    label: 'Sprinter',
    nickname: 'sprinter',
    confidence: 0.62,
    rationale: '5 s sprint is your strongest axis (70/100); explosive-leaning (tilt +20 pts).',
  },
};

describe('RiderProfile', () => {
  it('shows the rider-type badge, confidence and rationale', () => {
    render(<RiderProfile data={absolute} onSaved={() => {}} />);
    expect(screen.getByText('Sprinter')).toBeInTheDocument();
    expect(screen.getByText('62% confidence')).toBeInTheDocument();
    expect(screen.getByText(/explosive-leaning/)).toBeInTheDocument();
  });

  it('shows W/kg in absolute mode and no relative note', () => {
    render(<RiderProfile data={absolute} onSaved={() => {}} />);
    expect(screen.getByText(/18\.1 W\/kg/)).toBeInTheDocument();
    expect(screen.queryByText(/Relative profile/)).toBeNull();
  });

  it('shows relative note and hides W/kg in relative mode', () => {
    const relative: ProfileResponse = {
      ...absolute,
      mode: 'relative',
      sex: 'unspecified',
      weight_kg: null,
      anchors: absolute.anchors.map((a) => ({ ...a, w_per_kg: null })),
    };
    render(<RiderProfile data={relative} onSaved={() => {}} />);
    expect(screen.getByText(/Relative profile/)).toBeInTheDocument();
    // Per-anchor W/kg values are hidden (the note text mentions "W/kg", the data does not).
    expect(screen.queryByText(/18\.1 W\/kg/)).toBeNull();
    expect(screen.queryByText(/· .* W\/kg/)).toBeNull();
  });

  it('renders the insufficient-data message', () => {
    const insufficient: ProfileResponse = {
      ...absolute,
      mode: 'insufficient',
      rider_type: null,
    };
    render(<RiderProfile data={insufficient} onSaved={() => {}} />);
    expect(screen.getByText(/Not enough data/)).toBeInTheDocument();
  });

  it('pre-fills the weight/sex editor from settings', () => {
    render(<RiderProfile data={absolute} onSaved={() => {}} />);
    expect(screen.getByDisplayValue('72')).toBeInTheDocument();
  });

  it('saves edited weight/sex and notifies the parent', async () => {
    vi.mocked(api.updateSettings).mockResolvedValue({
      ftp_override: null,
      lthr_override: null,
      weight_kg: 75,
      sex: 'male',
      cadence_band_low: 0.65,
      cadence_band_high: 0.9,
    });
    const onSaved = vi.fn();
    const relative: ProfileResponse = {
      ...absolute,
      mode: 'relative',
      sex: 'unspecified',
      weight_kg: null,
      anchors: absolute.anchors.map((a) => ({ ...a, w_per_kg: null })),
    };
    render(<RiderProfile data={relative} onSaved={onSaved} />);

    await userEvent.type(screen.getByPlaceholderText('kg'), '75');
    await userEvent.selectOptions(screen.getByRole('combobox'), 'male');
    await userEvent.click(screen.getByRole('button', { name: /Save/ }));

    expect(api.updateSettings).toHaveBeenCalledWith({ weight_kg: 75, sex: 'male' });
    expect(onSaved).toHaveBeenCalledOnce();
  });
});
