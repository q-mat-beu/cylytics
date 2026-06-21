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
import type { FtpResponse } from '../api/types';
import { formatDate } from '../lib/format';

export function FtpTrendChart({ data }: { data: FtpResponse }) {
  if (data.history.length === 0) {
    return <p className="empty">No FTP history yet — sync rides with power data.</p>;
  }
  return (
    <ResponsiveContainer width="100%" height={280}>
      <LineChart data={data.history} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="var(--grid)" strokeDasharray="3 3" />
        <XAxis dataKey="date" tickFormatter={formatDate} stroke="var(--muted)" fontSize={12} />
        <YAxis domain={['auto', 'auto']} stroke="var(--muted)" fontSize={12} unit=" W" width={70} />
        <Tooltip
          contentStyle={{ background: 'var(--panel)', border: '1px solid var(--grid)' }}
          labelFormatter={(v) => formatDate(String(v))}
          formatter={(value, name) => [`${Number(value)} W`, String(name)]}
        />
        <Legend />
        <Line
          type="monotone"
          dataKey="ftp_w"
          name="eFTP (best estimate)"
          stroke="var(--orange)"
          strokeWidth={2}
          dot={false}
        />
        <Line
          type="monotone"
          dataKey="p20_ftp_w"
          name="95% of 20-min best"
          stroke="var(--blue)"
          strokeWidth={1.5}
          strokeDasharray="5 4"
          dot={false}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
