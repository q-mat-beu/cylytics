import { describe, expect, it } from 'vitest';
import {
  formatBpm,
  formatDuration,
  formatDurationShort,
  formatKm,
  formatKmh,
  formatWatts,
  formatWPrime,
} from './format';

describe('formatDuration', () => {
  it('formats hours', () => {
    expect(formatDuration(3661)).toBe('1:01 h');
    expect(formatDuration(7200)).toBe('2:00 h');
  });
  it('formats minutes', () => {
    expect(formatDuration(125)).toBe('2:05 min');
    expect(formatDuration(120)).toBe('2 min');
  });
  it('formats seconds', () => {
    expect(formatDuration(45)).toBe('45 s');
  });
});

describe('formatDurationShort', () => {
  it('covers the power-curve axis', () => {
    expect(formatDurationShort(5)).toBe('5s');
    expect(formatDurationShort(60)).toBe('1m');
    expect(formatDurationShort(1200)).toBe('20m');
    expect(formatDurationShort(3600)).toBe('1h');
  });
});

describe('metric units', () => {
  it('formats km/h', () => {
    expect(formatKmh(28.456)).toBe('28.5 km/h');
    expect(formatKmh(null)).toBe('–');
  });
  it('formats km with adaptive precision', () => {
    expect(formatKm(42.2)).toBe('42.2 km');
    expect(formatKm(120.4)).toBe('120 km');
  });
});

describe('power and HR', () => {
  it('rounds watts and bpm', () => {
    expect(formatWatts(249.6)).toBe('250 W');
    expect(formatWatts(null)).toBe('–');
    expect(formatBpm(161.4)).toBe('161 bpm');
  });
  it('formats W-prime in kJ', () => {
    expect(formatWPrime(20500)).toBe('20.5 kJ');
    expect(formatWPrime(null)).toBe('–');
  });
});
