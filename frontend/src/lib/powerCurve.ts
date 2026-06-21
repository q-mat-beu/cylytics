import type { PowerCurveResponse } from '../api/types';

export interface MergedCurvePoint {
  duration_s: number;
  current?: number;
  previous?: number;
  all_time?: number;
}

/** Merge the three windows into one log-x dataset keyed by duration. */
export function mergeCurves(data: PowerCurveResponse): MergedCurvePoint[] {
  const byDuration = new Map<number, MergedCurvePoint>();
  const add = (
    points: { duration_s: number; power_w: number }[],
    key: 'current' | 'previous' | 'all_time',
  ) => {
    for (const p of points) {
      const row = byDuration.get(p.duration_s) ?? { duration_s: p.duration_s };
      row[key] = p.power_w;
      byDuration.set(p.duration_s, row);
    }
  };
  add(data.current, 'current');
  add(data.previous, 'previous');
  add(data.all_time, 'all_time');
  return [...byDuration.values()].sort((a, b) => a.duration_s - b.duration_s);
}
