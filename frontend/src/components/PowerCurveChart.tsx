import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { PowerCurveResponse } from '../api/types';
import { formatDurationShort } from '../lib/format';
import { mergeCurves } from '../lib/powerCurve';

export function PowerCurveChart({ data }: { data: PowerCurveResponse }) {
  const merged = mergeCurves(data);
  if (merged.length === 0) {
    return <p className="empty">No power data yet.</p>;
  }
  return (
    <ResponsiveContainer width="100%" height={280}>
      <LineChart data={merged} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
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
        <YAxis stroke="var(--muted)" fontSize={12} unit=" W" width={70} />
        <Tooltip
          contentStyle={{ background: 'var(--panel)', border: '1px solid var(--grid)' }}
          labelFormatter={(v) => formatDurationShort(Number(v))}
          formatter={(value, name) => [`${Math.round(Number(value))} W`, String(name)]}
        />
        <Legend />
        <Line
          type="monotone"
          dataKey="all_time"
          name="All time"
          stroke="var(--muted)"
          strokeWidth={1}
          strokeDasharray="2 4"
          dot={false}
          connectNulls
        />
        <Line
          type="monotone"
          dataKey="previous"
          name={`Previous ${data.window_days}d`}
          stroke="var(--blue)"
          strokeWidth={1.5}
          strokeDasharray="5 4"
          dot={false}
          connectNulls
        />
        <Line
          type="monotone"
          dataKey="current"
          name={`Last ${data.window_days}d`}
          stroke="var(--orange)"
          strokeWidth={2}
          dot={{ r: 2 }}
          connectNulls
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
