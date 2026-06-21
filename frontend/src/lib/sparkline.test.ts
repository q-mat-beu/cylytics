import { describe, expect, it } from 'vitest';
import type { LatLon } from '../api/types';
import { sparklinePath } from './sparkline';

describe('sparklinePath', () => {
  it('returns empty for fewer than 2 points', () => {
    expect(sparklinePath([], 100, 50)).toBe('');
    expect(sparklinePath([[50, 8]], 100, 50)).toBe('');
  });

  it('starts with a moveto and contains linetos', () => {
    const route: LatLon[] = [
      [50.0, 8.0],
      [50.1, 8.1],
      [50.2, 8.0],
    ];
    const d = sparklinePath(route, 120, 64);
    expect(d.startsWith('M')).toBe(true);
    expect((d.match(/L/g) ?? []).length).toBe(2);
  });

  it('keeps all projected points within the padded box', () => {
    const route: LatLon[] = [
      [50.0, 8.0],
      [50.5, 8.9],
      [49.8, 8.3],
    ];
    const w = 120;
    const h = 64;
    const d = sparklinePath(route, w, h, 2);
    const coords = d.match(/-?\d+\.\d+/g)!.map(Number);
    for (let i = 0; i < coords.length; i += 2) {
      expect(coords[i]).toBeGreaterThanOrEqual(2);
      expect(coords[i]).toBeLessThanOrEqual(w - 2);
      expect(coords[i + 1]).toBeGreaterThanOrEqual(2);
      expect(coords[i + 1]).toBeLessThanOrEqual(h - 2);
    }
  });

  it('flips latitude (north is up): higher lat -> smaller y', () => {
    const route: LatLon[] = [
      [50.0, 8.0], // south
      [50.4, 8.0], // north, same lon
    ];
    const d = sparklinePath(route, 100, 100);
    const nums = d.match(/-?\d+\.\d+/g)!.map(Number);
    const y0 = nums[1];
    const y1 = nums[3];
    expect(y1).toBeLessThan(y0);
  });
});
