import { Link, useParams } from 'react-router-dom';
import { api } from '../api/client';
import { RidePowerCurveChart } from '../components/RidePowerCurveChart';
import { RideStreamsChart } from '../components/RideStreamsChart';
import { RouteMap } from '../components/RouteMap';
import {
  formatBpm,
  formatDate,
  formatDuration,
  formatKm,
  formatKmh,
  formatWatts,
} from '../lib/format';
import { useApi } from '../lib/useApi';

export function RideDetail() {
  const { id } = useParams();
  const rideId = Number(id);
  const { data, error } = useApi(() => api.activity(rideId), [rideId]);

  if (error) return <p className="error">Could not load ride: {error}</p>;
  if (!data) return <p className="empty">Loading…</p>;

  const intensity =
    data.normalized_power && data.avg_power
      ? (data.normalized_power / data.avg_power).toFixed(2)
      : null;

  return (
    <div className="ride-detail">
      <div className="ride-detail-head">
        <Link to="/rides" className="back-link">
          ← Rides
        </Link>
        <h2>{data.name || 'Ride'}</h2>
        <span className="ride-date">{formatDate(data.start_time_utc)}</span>
      </div>

      <div className="metric-grid">
        <Metric label="Duration" value={formatDuration(data.duration_s)} />
        <Metric label="Distance" value={formatKm(data.distance_km)} />
        <Metric label="Elevation" value={`${Math.round(data.elevation_gain_m)} m`} />
        <Metric label="Avg speed" value={formatKmh(data.avg_speed_kmh)} />
        <Metric label="Avg power" value={formatWatts(data.avg_power)} />
        <Metric label="Norm. power" value={formatWatts(data.normalized_power)} />
        {intensity && <Metric label="VI" value={intensity} />}
        <Metric label="Avg HR" value={formatBpm(data.avg_hr)} />
        <Metric label="Max HR" value={formatBpm(data.max_hr)} />
        <Metric
          label="Avg cadence"
          value={data.avg_cadence != null ? `${Math.round(data.avg_cadence)} rpm` : '–'}
        />
        <Metric
          label="Decoupling"
          value={data.decoupling_pct != null ? `${data.decoupling_pct.toFixed(1)} %` : '–'}
        />
      </div>

      <section className="panel">
        <h3>Route</h3>
        <RouteMap route={data.route} bounds={data.bounds} />
      </section>

      <section className="panel">
        <h3>Streams</h3>
        <RideStreamsChart streams={data.streams} />
      </section>

      <section className="panel">
        <h3>Power curve</h3>
        <RidePowerCurveChart efforts={data.best_efforts} />
      </section>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="metric">
      <span className="metric-label">{label}</span>
      <span className="metric-value">{value}</span>
    </div>
  );
}
