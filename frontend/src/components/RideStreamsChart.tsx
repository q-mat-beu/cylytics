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
import type { StreamPoint } from '../api/types';
import { formatDuration } from '../lib/format';

export function RideStreamsChart({ streams }: { streams: StreamPoint[] }) {
  if (streams.length === 0) {
    return <p className="empty">No stream data.</p>;
  }
  return (
    <ResponsiveContainer width="100%" height={300}>
      <LineChart data={streams} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="var(--grid)" strokeDasharray="3 3" />
        <XAxis
          dataKey="t"
          tickFormatter={(t) => formatDuration(Number(t))}
          stroke="var(--muted)"
          fontSize={12}
          minTickGap={48}
        />
        <YAxis yAxisId="power" stroke="var(--muted)" fontSize={12} width={44} unit=" W" />
        <YAxis yAxisId="hr" orientation="right" stroke="var(--muted)" fontSize={12} width={44} />
        <Tooltip
          contentStyle={{ background: 'var(--panel)', border: '1px solid var(--grid)' }}
          labelFormatter={(t) => formatDuration(Number(t))}
        />
        <Legend />
        <Line
          yAxisId="power"
          type="monotone"
          dataKey="power_w"
          name="Power (W)"
          stroke="var(--orange)"
          strokeWidth={1}
          dot={false}
          connectNulls
        />
        <Line
          yAxisId="hr"
          type="monotone"
          dataKey="hr_bpm"
          name="HR (bpm)"
          stroke="var(--red)"
          strokeWidth={1}
          dot={false}
          connectNulls
        />
        <Line
          yAxisId="hr"
          type="monotone"
          dataKey="cadence_rpm"
          name="Cadence (rpm)"
          stroke="var(--blue)"
          strokeWidth={1}
          dot={false}
          connectNulls
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
