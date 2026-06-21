import { useState } from 'react';
import {
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
} from 'recharts';
import { api } from '../api/client';
import type { AnchorKey, ProfileResponse } from '../api/types';

const AXIS_LABEL: Record<AnchorKey, string> = {
  neuromuscular: 'Sprint (5s)',
  anaerobic: 'Anaerobic (1m)',
  vo2max: 'VO₂max (5m)',
  threshold: 'Threshold',
};

const NICK_ACCENT: Record<string, string> = {
  sprinter: 'red',
  puncheur: 'blue',
  'all-rounder': 'green',
  diesel: 'orange',
};

export function RiderProfile({ data, onSaved }: { data: ProfileResponse; onSaved: () => void }) {
  if (data.mode === 'insufficient') {
    return (
      <p className="empty">
        Not enough data yet — need ride history with power (a 5 min effort and an FTP estimate)
        before a rider profile can be built.
      </p>
    );
  }

  const radar = data.anchors.map((a) => ({
    axis: AXIS_LABEL[a.key],
    score: a.score ?? 0,
  }));
  const rt = data.rider_type;
  const accent = rt ? (NICK_ACCENT[rt.nickname] ?? 'orange') : 'orange';

  return (
    <div className="rider-profile">
      <div className="profile-chart">
        <ResponsiveContainer width="100%" height={260}>
          <RadarChart data={radar} outerRadius="72%">
            <PolarGrid stroke="var(--grid)" />
            <PolarAngleAxis dataKey="axis" tick={{ fill: 'var(--muted)', fontSize: 12 }} />
            <PolarRadiusAxis
              domain={[0, 100]}
              tick={{ fill: 'var(--muted)', fontSize: 10 }}
              angle={90}
            />
            <Radar
              dataKey="score"
              stroke={`var(--${accent})`}
              fill={`var(--${accent})`}
              fillOpacity={0.35}
            />
          </RadarChart>
        </ResponsiveContainer>
      </div>

      <div className="profile-side">
        {rt && (
          <div className={`rider-badge accent-${accent}`}>
            <div className="rider-badge-label">{rt.label}</div>
            <div className="rider-badge-conf">{Math.round(rt.confidence * 100)}% confidence</div>
          </div>
        )}
        {rt && <p className="rider-rationale">{rt.rationale}</p>}

        <table className="anchor-table">
          <tbody>
            {data.anchors.map((a) => (
              <tr key={a.key}>
                <td>{AXIS_LABEL[a.key]}</td>
                <td className="anchor-score">{a.score != null ? Math.round(a.score) : '–'}</td>
                <td className="anchor-detail">
                  {a.watts != null ? `${Math.round(a.watts)} W` : '–'}
                  {a.w_per_kg != null ? ` · ${a.w_per_kg.toFixed(1)} W/kg` : ''}
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        <ProfileSettings data={data} onSaved={onSaved} />
      </div>
    </div>
  );
}

function ProfileSettings({ data, onSaved }: { data: ProfileResponse; onSaved: () => void }) {
  const [weight, setWeight] = useState(data.weight_kg != null ? String(data.weight_kg) : '');
  const [sex, setSex] = useState(data.sex);
  const [saving, setSaving] = useState(false);

  const save = async () => {
    setSaving(true);
    try {
      await api.updateSettings({
        weight_kg: weight === '' ? null : Number(weight),
        sex,
      });
      onSaved();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="profile-settings">
      {data.mode === 'relative' && (
        <p className="profile-note">
          Relative profile (shape only). Set weight and sex for absolute W/kg scores.
        </p>
      )}
      <div className="profile-settings-row">
        <label>
          Weight
          <input
            type="number"
            inputMode="decimal"
            value={weight}
            onChange={(e) => setWeight(e.target.value)}
            placeholder="kg"
          />
        </label>
        <label>
          Sex
          <select value={sex} onChange={(e) => setSex(e.target.value as typeof sex)}>
            <option value="unspecified">—</option>
            <option value="male">male</option>
            <option value="female">female</option>
          </select>
        </label>
        <button onClick={save} disabled={saving}>
          {saving ? 'Saving…' : 'Save'}
        </button>
      </div>
    </div>
  );
}
