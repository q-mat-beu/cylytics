import {
  Bar,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { CadenceResponse } from '../api/types';

export function CadenceChart({ data }: { data: CadenceResponse }) {
  if (data.error) return <p className="empty">{data.error}</p>;
  if (data.bins.length === 0) return <p className="empty">No cadence data in window.</p>;

  const rows = data.bins.map((b) => ({
    ...b,
    label: `${b.cadence_low}–${b.cadence_low + 4}`,
    minutes: Math.round(b.n_samples / 60),
  }));

  return (
    <>
      {data.optimal_cadence != null && (
        <p className="chart-note">
          Most efficient cadence:{' '}
          <strong>
            {data.optimal_cadence}–{data.optimal_cadence + 4} rpm
          </strong>{' '}
          (lowest heartbeats per watt at {Math.round(data.band_low_w ?? 0)}–
          {Math.round(data.band_high_w ?? 0)} W steady riding)
        </p>
      )}
      <ResponsiveContainer width="100%" height={260}>
        <ComposedChart data={rows} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
          <CartesianGrid stroke="var(--grid)" strokeDasharray="3 3" />
          <XAxis dataKey="label" stroke="var(--muted)" fontSize={12} unit="" />
          <YAxis
            yAxisId="cost"
            stroke="var(--muted)"
            fontSize={12}
            domain={['auto', 'auto']}
            width={70}
            tickFormatter={(v: number) => v.toFixed(2)}
          />
          <YAxis
            yAxisId="time"
            orientation="right"
            stroke="var(--muted)"
            fontSize={12}
            unit=" min"
            width={70}
          />
          <Tooltip
            contentStyle={{ background: 'var(--panel)', border: '1px solid var(--grid)' }}
            formatter={(value, name) =>
              name === 'Time in bin'
                ? [`${Number(value)} min`, String(name)]
                : [Number(value).toFixed(3), String(name)]
            }
          />
          <Legend />
          <Bar yAxisId="time" dataKey="minutes" name="Time in bin" fill="var(--grid)" opacity={0.7}>
            {rows.map((row) => (
              <Cell
                key={row.cadence_low}
                fill={row.cadence_low === data.optimal_cadence ? 'var(--green)' : 'var(--grid)'}
              />
            ))}
          </Bar>
          <Line
            yAxisId="cost"
            type="monotone"
            dataKey="hr_per_watt"
            name="Heartbeats per watt"
            stroke="var(--orange)"
            strokeWidth={2}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </>
  );
}
