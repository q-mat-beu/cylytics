import {
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { LthrResponse } from '../api/types';
import { formatDate } from '../lib/format';

export function EfTrendChart({ data }: { data: LthrResponse }) {
  const points = data.ef_trend
    .filter((p) => p.ef != null)
    .map((p) => ({ ...p, ts: new Date(p.date).getTime() }));
  if (points.length === 0) {
    return <p className="empty">No efficiency data yet — needs rides with power and HR.</p>;
  }
  return (
    <ResponsiveContainer width="100%" height={260}>
      <ScatterChart margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="var(--grid)" strokeDasharray="3 3" />
        <XAxis
          dataKey="ts"
          type="number"
          domain={['dataMin', 'dataMax']}
          tickFormatter={(v) => formatDate(new Date(v).toISOString())}
          stroke="var(--muted)"
          fontSize={12}
        />
        <YAxis
          dataKey="ef"
          stroke="var(--muted)"
          fontSize={12}
          domain={['auto', 'auto']}
          width={50}
          tickFormatter={(v: number) => v.toFixed(2)}
        />
        <Tooltip
          contentStyle={{ background: 'var(--panel)', border: '1px solid var(--grid)' }}
          formatter={(value, name) => [Number(value).toFixed(3), String(name)]}
          labelFormatter={() => ''}
        />
        <Legend />
        <Scatter name="Efficiency factor (NP / avg HR)" data={points} fill="var(--blue)" />
      </ScatterChart>
    </ResponsiveContainer>
  );
}
