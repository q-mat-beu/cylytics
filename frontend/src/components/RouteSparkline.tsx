import type { LatLon } from '../api/types';
import { sparklinePath } from '../lib/sparkline';

interface Props {
  route: LatLon[] | null;
  width?: number;
  height?: number;
}

export function RouteSparkline({ route, width = 120, height = 64 }: Props) {
  if (!route || route.length < 2) {
    return (
      <div className="sparkline-placeholder" style={{ width, height }} aria-label="no GPS">
        <span>no GPS</span>
      </div>
    );
  }
  const d = sparklinePath(route, width, height);
  return (
    <svg className="sparkline" width={width} height={height} role="img" aria-label="route preview">
      <path d={d} fill="none" stroke="var(--orange)" strokeWidth={1.5} strokeLinejoin="round" />
    </svg>
  );
}
