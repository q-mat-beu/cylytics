import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type {
  CadenceResponse,
  FtpResponse,
  LoadResponse,
  LthrResponse,
  PowerCurveResponse,
} from '../api/types';
import type { RideBestEffort, StreamPoint } from '../api/types';
import { CadenceChart } from './CadenceChart';
import { EfTrendChart } from './EfTrendChart';
import { FtpTrendChart } from './FtpTrendChart';
import { PmcChart } from './PmcChart';
import { PowerCurveChart } from './PowerCurveChart';
import { RidePowerCurveChart } from './RidePowerCurveChart';
import { RideStreamsChart } from './RideStreamsChart';

describe('FtpTrendChart', () => {
  it('shows empty state with no history', () => {
    const data: FtpResponse = {
      current: {
        ftp_w: null,
        method: 'none',
        cp_w: null,
        w_prime_j: null,
        p20_ftp_w: null,
        fit_durations: [],
        r_squared: null,
      },
      ftp_override: null,
      window_days: 90,
      history: [],
    };
    render(<FtpTrendChart data={data} />);
    expect(screen.getByText(/No FTP history/)).toBeInTheDocument();
  });

  it('renders with history without throwing', () => {
    const data: FtpResponse = {
      current: {
        ftp_w: 250,
        method: 'cp_model',
        cp_w: 250,
        w_prime_j: 20000,
        p20_ftp_w: 248,
        fit_durations: [180, 300, 1200],
        r_squared: 0.99,
      },
      ftp_override: null,
      window_days: 90,
      history: [
        { date: '2026-05-01', ftp_w: 250, method: 'cp_model', p20_ftp_w: 248, w_prime_j: 20000 },
      ],
    };
    const { container } = render(<FtpTrendChart data={data} />);
    expect(container).toBeTruthy();
  });
});

describe('PowerCurveChart', () => {
  it('shows empty state with no points', () => {
    const data: PowerCurveResponse = { window_days: 90, current: [], previous: [], all_time: [] };
    render(<PowerCurveChart data={data} />);
    expect(screen.getByText(/No power data/)).toBeInTheDocument();
  });

  it('renders with points', () => {
    const data: PowerCurveResponse = {
      window_days: 90,
      current: [{ duration_s: 60, power_w: 320 }],
      previous: [],
      all_time: [{ duration_s: 60, power_w: 350 }],
    };
    const { container } = render(<PowerCurveChart data={data} />);
    expect(container).toBeTruthy();
  });
});

describe('CadenceChart', () => {
  it('shows the backend error message', () => {
    const data: CadenceResponse = { optimal_cadence: null, bins: [], error: 'no FTP available' };
    render(<CadenceChart data={data} />);
    expect(screen.getByText(/no FTP available/)).toBeInTheDocument();
  });

  it('shows empty state when no bins', () => {
    const data: CadenceResponse = { optimal_cadence: null, bins: [] };
    render(<CadenceChart data={data} />);
    expect(screen.getByText(/No cadence data/)).toBeInTheDocument();
  });

  it('renders bins and the optimal-cadence note', () => {
    const data: CadenceResponse = {
      ftp_w: 250,
      window_days: 90,
      band_low_w: 162,
      band_high_w: 225,
      optimal_cadence: 85,
      bins: [
        { cadence_low: 80, n_samples: 600, avg_power_w: 200, avg_hr_bpm: 140, hr_per_watt: 0.7 },
        { cadence_low: 85, n_samples: 700, avg_power_w: 200, avg_hr_bpm: 135, hr_per_watt: 0.67 },
      ],
    };
    render(<CadenceChart data={data} />);
    expect(screen.getByText(/Most efficient cadence/)).toBeInTheDocument();
    expect(screen.getByText(/85–89 rpm/)).toBeInTheDocument();
  });
});

describe('PmcChart', () => {
  it('shows empty state', () => {
    const data: LoadResponse = { ftp_w: null, ftp_method: 'none', pmc: [] };
    render(<PmcChart data={data} />);
    expect(screen.getByText(/No training load/)).toBeInTheDocument();
  });

  it('renders with pmc points', () => {
    const data: LoadResponse = {
      ftp_w: 250,
      ftp_method: 'cp_model',
      pmc: [{ date: '2026-05-01', tss: 80, ctl: 50, atl: 60, tsb: -10 }],
    };
    const { container } = render(<PmcChart data={data} />);
    expect(container).toBeTruthy();
  });
});

describe('EfTrendChart', () => {
  it('shows empty state with no ef points', () => {
    const data: LthrResponse = {
      lthr_bpm: null,
      best_20min_hr: null,
      lthr_override: null,
      window_days: 90,
      ef_trend: [],
    };
    render(<EfTrendChart data={data} />);
    expect(screen.getByText(/No efficiency data/)).toBeInTheDocument();
  });

  it('renders with ef points', () => {
    const data: LthrResponse = {
      lthr_bpm: 160,
      best_20min_hr: 168,
      lthr_override: null,
      window_days: 90,
      ef_trend: [{ date: '2026-05-01', activity_id: 1, ef: 1.6, decoupling_pct: 3 }],
    };
    const { container } = render(<EfTrendChart data={data} />);
    expect(container).toBeTruthy();
  });
});

describe('RideStreamsChart', () => {
  it('shows empty state', () => {
    render(<RideStreamsChart streams={[]} />);
    expect(screen.getByText(/No stream data/)).toBeInTheDocument();
  });

  it('renders with stream points', () => {
    const streams: StreamPoint[] = [
      { t: 0, power_w: 200, hr_bpm: 140, cadence_rpm: 86, speed_kmh: 30, altitude_m: 100 },
      { t: 1, power_w: 210, hr_bpm: 142, cadence_rpm: 88, speed_kmh: 31, altitude_m: 101 },
    ];
    const { container } = render(<RideStreamsChart streams={streams} />);
    expect(container).toBeTruthy();
  });
});

describe('RidePowerCurveChart', () => {
  it('shows empty state when no power efforts', () => {
    const efforts: RideBestEffort[] = [{ duration_s: 60, power_w: null, hr_bpm: 150 }];
    render(<RidePowerCurveChart efforts={efforts} />);
    expect(screen.getByText(/No power data for this ride/)).toBeInTheDocument();
  });

  it('renders with power efforts', () => {
    const efforts: RideBestEffort[] = [
      { duration_s: 60, power_w: 320, hr_bpm: 160 },
      { duration_s: 300, power_w: 280, hr_bpm: 165 },
    ];
    const { container } = render(<RidePowerCurveChart efforts={efforts} />);
    expect(container).toBeTruthy();
  });
});
