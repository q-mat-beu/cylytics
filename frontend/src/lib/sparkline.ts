import type { LatLon } from '../api/types';

/**
 * Project a lat/lon polyline into an SVG path string fitting a width×height box.
 * Equirectangular projection (longitude scaled by cos(lat)) so the route keeps a
 * sensible aspect ratio; y is flipped because latitude increases upward.
 */
export function sparklinePath(points: LatLon[], width: number, height: number, pad = 2): string {
  if (points.length < 2) return '';
  const lats = points.map((p) => p[0]);
  const lons = points.map((p) => p[1]);
  const minLat = Math.min(...lats);
  const maxLat = Math.max(...lats);
  const minLon = Math.min(...lons);
  const maxLon = Math.max(...lons);
  const cos = Math.cos((((minLat + maxLat) / 2) * Math.PI) / 180);

  const spanX = Math.max((maxLon - minLon) * cos, 1e-9);
  const spanY = Math.max(maxLat - minLat, 1e-9);
  const w = width - 2 * pad;
  const h = height - 2 * pad;
  const scale = Math.min(w / spanX, h / spanY);
  const offX = pad + (w - spanX * scale) / 2;
  const offY = pad + (h - spanY * scale) / 2;

  return points
    .map(([lat, lon], i) => {
      const x = offX + (lon - minLon) * cos * scale;
      const y = offY + (maxLat - lat) * scale;
      return `${i === 0 ? 'M' : 'L'}${x.toFixed(1)} ${y.toFixed(1)}`;
    })
    .join(' ');
}
