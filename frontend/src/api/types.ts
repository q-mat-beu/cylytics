export type LatLon = [number, number];

export interface ActivitySummary {
  id: number;
  start_time_utc: string;
  name: string;
  duration_s: number;
  distance_km: number;
  elevation_gain_m: number;
  avg_power: number | null;
  normalized_power: number | null;
  avg_hr: number | null;
  max_hr: number | null;
  avg_cadence: number | null;
  avg_speed_kmh: number | null;
  decoupling_pct: number | null;
  has_gps: boolean;
  route_preview: LatLon[] | null;
}

export interface ActivitiesResponse {
  total: number;
  activities: ActivitySummary[];
}

export interface StreamPoint {
  t: number;
  power_w: number | null;
  hr_bpm: number | null;
  cadence_rpm: number | null;
  speed_kmh: number | null;
  altitude_m: number | null;
}

export interface RideBestEffort {
  duration_s: number;
  power_w: number | null;
  hr_bpm: number | null;
}

export interface ActivityDetail extends ActivitySummary {
  streams: StreamPoint[];
  route: LatLon[];
  bounds: [LatLon, LatLon] | null;
  best_efforts: RideBestEffort[];
}

export interface FtpCurrent {
  ftp_w: number | null;
  method: 'cp_model' | 'p20' | 'none';
  cp_w: number | null;
  w_prime_j: number | null;
  p20_ftp_w: number | null;
  fit_durations: number[];
  r_squared: number | null;
}

export interface FtpHistoryPoint {
  date: string;
  ftp_w: number;
  method: string;
  p20_ftp_w: number | null;
  w_prime_j: number | null;
}

export interface FtpResponse {
  current: FtpCurrent;
  ftp_override: number | null;
  window_days: number;
  history: FtpHistoryPoint[];
}

export interface PowerCurvePoint {
  duration_s: number;
  power_w: number;
}

export interface PowerCurveResponse {
  window_days: number;
  current: PowerCurvePoint[];
  previous: PowerCurvePoint[];
  all_time: PowerCurvePoint[];
}

export interface EfTrendPoint {
  date: string;
  activity_id: number;
  ef: number | null;
  decoupling_pct: number | null;
}

export interface LthrResponse {
  lthr_bpm: number | null;
  best_20min_hr: number | null;
  lthr_override: number | null;
  window_days: number;
  ef_trend: EfTrendPoint[];
}

export interface CadenceBin {
  cadence_low: number;
  n_samples: number;
  avg_power_w: number;
  avg_hr_bpm: number;
  hr_per_watt: number;
}

export interface CadenceResponse {
  ftp_w?: number;
  window_days?: number;
  band_low_w?: number;
  band_high_w?: number;
  optimal_cadence: number | null;
  bins: CadenceBin[];
  error?: string;
}

export interface PmcPoint {
  date: string;
  tss: number;
  ctl: number;
  atl: number;
  tsb: number;
}

export interface LoadResponse {
  ftp_w: number | null;
  ftp_method: string;
  pmc: PmcPoint[];
}

export type AnchorKey = 'neuromuscular' | 'anaerobic' | 'vo2max' | 'threshold';

export interface ProfileAnchor {
  key: AnchorKey;
  duration_s: number | null;
  watts: number | null;
  w_per_kg: number | null;
  score: number | null;
}

export interface RiderType {
  label: string;
  nickname: string;
  confidence: number;
  rationale: string;
}

export interface ProfileResponse {
  mode: 'absolute' | 'relative' | 'insufficient';
  sex: 'male' | 'female' | 'unspecified';
  weight_kg: number | null;
  window_days: number;
  n_rides: number;
  anchors: ProfileAnchor[];
  rider_type: RiderType | null;
}

export interface Settings {
  ftp_override: number | null;
  lthr_override: number | null;
  weight_kg: number | null;
  sex: 'male' | 'female' | 'unspecified';
  cadence_band_low: number;
  cadence_band_high: number;
}

export interface SyncResponse {
  fetched: number;
  added: number;
  skipped: number;
  errors: string[];
  profile_applied: { weight_kg?: number; sex?: string };
}

export interface SyncStatus {
  activity_count: number;
  last_synced_at: string | null;
}
