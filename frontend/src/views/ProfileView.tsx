import { useState } from 'react';
import { api } from '../api/client';
import { RiderProfile } from '../components/RiderProfile';
import { useApi, useRefreshKey } from '../lib/useApi';

export function ProfileView() {
  const refreshKey = useRefreshKey();
  const [localRefresh, setLocalRefresh] = useState(0);
  const { data, error } = useApi(() => api.profile(), [refreshKey, localRefresh]);

  if (error) return <p className="error">Could not load profile: {error}</p>;
  if (!data) return <p className="empty">Loading…</p>;

  return (
    <section className="panel">
      <h2>
        Rider profile{' '}
        <span className="hint">
          power profile over the last {data.window_days} days
          {data.mode === 'relative' ? ' · relative (shape only)' : ''}
        </span>
      </h2>
      <RiderProfile data={data} onSaved={() => setLocalRefresh((n) => n + 1)} />
    </section>
  );
}
