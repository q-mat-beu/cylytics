/** Formatting helpers. Units are metric: km, km/h, m, W, bpm. */

export function formatDuration(seconds: number): string {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  if (h > 0) return `${h}:${String(m).padStart(2, '0')} h`;
  const s = Math.round(seconds % 60);
  if (m > 0) return s > 0 ? `${m}:${String(s).padStart(2, '0')} min` : `${m} min`;
  return `${s} s`;
}

/** Axis label for power-curve durations: 5s, 1m, 20m, 1h. */
export function formatDurationShort(seconds: number): string {
  if (seconds < 60) return `${seconds}s`;
  if (seconds < 3600) return `${Math.round(seconds / 60)}m`;
  return `${+(seconds / 3600).toFixed(1)}h`;
}

export function formatKm(km: number): string {
  return `${km.toFixed(km >= 100 ? 0 : 1)} km`;
}

export function formatKmh(kmh: number | null): string {
  return kmh == null ? '–' : `${kmh.toFixed(1)} km/h`;
}

export function formatWatts(w: number | null): string {
  return w == null ? '–' : `${Math.round(w)} W`;
}

export function formatBpm(bpm: number | null): string {
  return bpm == null ? '–' : `${Math.round(bpm)} bpm`;
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('de-DE', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  });
}

/** W' in kJ for display. */
export function formatWPrime(j: number | null): string {
  return j == null ? '–' : `${(j / 1000).toFixed(1)} kJ`;
}
