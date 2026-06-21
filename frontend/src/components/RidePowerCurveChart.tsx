import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { RideBestEffort } from '../api/types';
import { formatDurationShort } from '../lib/format';

export function RidePowerCurveChart({ efforts }: { efforts: RideBestEffort[] }) {
  const points = efforts.filter((e) => e.power_w != null);
  if (points.length === 0) {
    return <p className="empty">No power data for this ride.</p>;
  }
  return (
    <ResponsiveContainer width="100%" height={240}>
      <LineChart data={points} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="var(--grid)" strokeDasharray="3 3" />
        <XAxis
          dataKey="duration_s"
          type="number"
          scale="log"
          domain={['dataMin', 'dataMax']}
          ticks={[1, 5, 15, 60, 300, 1200, 3600]}
          tickFormatter={formatDurationShort}
          stroke="var(--muted)"
          fontSize={12}
        />
        <YAxis stroke="var(--muted)" fontSize={12} unit=" W" width={56} />
        <Tooltip
          contentStyle={{ background: 'var(--panel)', border: '1px solid var(--grid)' }}
          labelFormatter={(v) => formatDurationShort(Number(v))}
          formatter={(value) => [`${Math.round(Number(value))} W`, 'best']}
        />
        <Line
          type="monotone"
          dataKey="power_w"
          name="Mean-max power"
          stroke="var(--orange)"
          strokeWidth={2}
          dot={{ r: 2 }}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
