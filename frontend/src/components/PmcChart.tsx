import {
  Area,
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { LoadResponse } from '../api/types';
import { formatDate } from '../lib/format';

export function PmcChart({ data }: { data: LoadResponse }) {
  if (data.pmc.length === 0) {
    return <p className="empty">No training load yet — needs FTP and synced rides.</p>;
  }
  // Show the last year at most; the full series can be long.
  const points = data.pmc.slice(-365);
  return (
    <ResponsiveContainer width="100%" height={280}>
      <ComposedChart data={points} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="var(--grid)" strokeDasharray="3 3" />
        <XAxis
          dataKey="date"
          tickFormatter={formatDate}
          stroke="var(--muted)"
          fontSize={12}
          minTickGap={40}
        />
        <YAxis stroke="var(--muted)" fontSize={12} width={50} />
        <Tooltip
          contentStyle={{ background: 'var(--panel)', border: '1px solid var(--grid)' }}
          labelFormatter={(v) => formatDate(String(v))}
        />
        <Legend />
        <ReferenceLine y={0} stroke="var(--muted)" />
        <Bar dataKey="tss" name="Daily TSS" fill="var(--grid)" opacity={0.6} />
        <Area
          type="monotone"
          dataKey="tsb"
          name="Form (TSB)"
          fill="var(--green)"
          stroke="none"
          opacity={0.25}
        />
        <Line
          type="monotone"
          dataKey="ctl"
          name="Fitness (CTL)"
          stroke="var(--orange)"
          strokeWidth={2}
          dot={false}
        />
        <Line
          type="monotone"
          dataKey="atl"
          name="Fatigue (ATL)"
          stroke="var(--red)"
          strokeWidth={1.5}
          dot={false}
        />
      </ComposedChart>
    </ResponsiveContainer>
  );
}
