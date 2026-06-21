import type {
  ActivitiesResponse,
  ActivityDetail,
  CadenceResponse,
  FtpResponse,
  LoadResponse,
  LthrResponse,
  PowerCurveResponse,
  ProfileResponse,
  Settings,
  SyncResponse,
  SyncStatus,
} from './types';

const BASE = '/api';

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) {
    throw new Error(`${path}: ${res.status} ${await res.text()}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  activities: (limit = 50) => get<ActivitiesResponse>(`/activities?limit=${limit}`),
  activity: (id: number) => get<ActivityDetail>(`/activities/${id}`),
  ftp: (windowDays = 90) => get<FtpResponse>(`/analytics/ftp?window=${windowDays}`),
  powerCurve: (windowDays = 90) =>
    get<PowerCurveResponse>(`/analytics/power-curve?window=${windowDays}`),
  lthr: (windowDays = 90) => get<LthrResponse>(`/analytics/lthr?window=${windowDays}`),
  cadence: (windowDays = 90) => get<CadenceResponse>(`/analytics/cadence?window=${windowDays}`),
  load: () => get<LoadResponse>('/analytics/load'),
  profile: (windowDays = 90) => get<ProfileResponse>(`/analytics/profile?window=${windowDays}`),
  settings: () => get<Settings>('/settings'),
  updateSettings: async (patch: Partial<Settings>): Promise<Settings> => {
    const res = await fetch(`${BASE}/settings`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(patch),
    });
    if (!res.ok) throw new Error(`settings update failed: ${res.status}`);
    return res.json();
  },
  syncStatus: () => get<SyncStatus>('/sync/status'),
  sync: async (): Promise<SyncResponse> => {
    const res = await fetch(`${BASE}/sync`, { method: 'POST' });
    if (!res.ok) {
      const body = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(body.detail ?? `sync failed: ${res.status}`);
    }
    return res.json();
  },
};
