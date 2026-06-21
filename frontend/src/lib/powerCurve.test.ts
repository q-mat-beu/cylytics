import { describe, expect, it } from 'vitest';
import type { PowerCurveResponse } from '../api/types';
import { mergeCurves } from './powerCurve';

const response: PowerCurveResponse = {
  window_days: 90,
  current: [
    { duration_s: 60, power_w: 320 },
    { duration_s: 1200, power_w: 250 },
  ],
  previous: [{ duration_s: 60, power_w: 300 }],
  all_time: [
    { duration_s: 60, power_w: 350 },
    { duration_s: 3600, power_w: 230 },
  ],
};

describe('mergeCurves', () => {
  it('merges windows by duration, sorted ascending', () => {
    const merged = mergeCurves(response);
    expect(merged.map((m) => m.duration_s)).toEqual([60, 1200, 3600]);
    expect(merged[0]).toEqual({ duration_s: 60, current: 320, previous: 300, all_time: 350 });
  });

  it('leaves missing windows undefined', () => {
    const merged = mergeCurves(response);
    expect(merged[1].previous).toBeUndefined();
    expect(merged[2].current).toBeUndefined();
  });

  it('handles empty response', () => {
    expect(mergeCurves({ window_days: 90, current: [], previous: [], all_time: [] })).toEqual([]);
  });
});
