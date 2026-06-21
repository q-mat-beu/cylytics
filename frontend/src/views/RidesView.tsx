import { Link } from 'react-router-dom';
import { api } from '../api/client';
import type { ActivitySummary } from '../api/types';
import { RouteSparkline } from '../components/RouteSparkline';
import {
  formatBpm,
  formatDate,
  formatDuration,
  formatKm,
  formatKmh,
  formatWatts,
} from '../lib/format';
import { useApi, useRefreshKey } from '../lib/useApi';

export function RidesView() {
  const refreshKey = useRefreshKey();
  const { data, error } = useApi(() => api.activities(100), [refreshKey]);

  if (error) return <p className="error">Could not load rides: {error}</p>;
  if (!data) return <p className="empty">Loading…</p>;
  if (data.activities.length === 0) return <p className="empty">No rides synced yet.</p>;

  return (
    <div className="rides-list">
      {data.activities.map((a) => (
        <RideRow key={a.id} ride={a} />
      ))}
    </div>
  );
}

function RideRow({ ride }: { ride: ActivitySummary }) {
  return (
    <Link to={`/rides/${ride.id}`} className="ride-row">
      <RouteSparkline route={ride.route_preview} />
      <div className="ride-row-main">
        <div className="ride-row-title">
          <span className="ride-name">{ride.name || 'Ride'}</span>
          <span className="ride-date">{formatDate(ride.start_time_utc)}</span>
        </div>
        <div className="ride-row-stats">
          <Stat label="Distance" value={formatKm(ride.distance_km)} />
          <Stat label="Time" value={formatDuration(ride.duration_s)} />
          <Stat label="Speed" value={formatKmh(ride.avg_speed_kmh)} />
          <Stat label="NP" value={formatWatts(ride.normalized_power)} />
          <Stat label="Avg HR" value={formatBpm(ride.avg_hr)} />
        </div>
      </div>
    </Link>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="ride-stat">
      <span className="ride-stat-label">{label}</span>
      <span className="ride-stat-value">{value}</span>
    </div>
  );
}
