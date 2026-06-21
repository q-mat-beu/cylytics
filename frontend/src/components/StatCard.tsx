interface Props {
  label: string;
  value: string;
  sub?: string;
  accent?: 'orange' | 'blue' | 'green' | 'red';
}

export function StatCard({ label, value, sub, accent = 'orange' }: Props) {
  return (
    <div className={`stat-card accent-${accent}`}>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
      {sub && <div className="stat-sub">{sub}</div>}
    </div>
  );
}
