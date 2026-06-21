import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from './client';

function mockFetch(impl: (url: string, init?: RequestInit) => Partial<Response>) {
  return vi.fn((url: string, init?: RequestInit) => {
    const res = impl(url, init);
    return Promise.resolve(res as Response);
  });
}

beforeEach(() => {
  vi.stubGlobal('fetch', undefined);
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe('api GET helpers', () => {
  it('fetches and parses JSON for a GET endpoint', async () => {
    const fetchMock = mockFetch((url) => {
      expect(url).toBe('/api/analytics/ftp?window=90');
      return { ok: true, json: () => Promise.resolve({ window_days: 90 }) };
    });
    vi.stubGlobal('fetch', fetchMock);
    const body = await api.ftp();
    expect(body.window_days).toBe(90);
  });

  it('passes a custom window through', async () => {
    const fetchMock = mockFetch((url) => {
      expect(url).toContain('window=30');
      return { ok: true, json: () => Promise.resolve({}) };
    });
    vi.stubGlobal('fetch', fetchMock);
    await api.powerCurve(30);
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it('throws with status and body text on a failed GET', async () => {
    vi.stubGlobal(
      'fetch',
      mockFetch(() => ({
        ok: false,
        status: 500,
        text: () => Promise.resolve('boom'),
      })),
    );
    await expect(api.load()).rejects.toThrow(/500 boom/);
  });
});

describe('api GET method coverage', () => {
  it('each GET method calls its endpoint', async () => {
    const calls: string[] = [];
    vi.stubGlobal(
      'fetch',
      mockFetch((url) => {
        calls.push(url);
        return { ok: true, json: () => Promise.resolve({}) };
      }),
    );
    await Promise.all([
      api.activities(),
      api.lthr(),
      api.cadence(),
      api.profile(),
      api.settings(),
      api.syncStatus(),
    ]);
    expect(calls).toEqual([
      '/api/activities?limit=50',
      '/api/analytics/lthr?window=90',
      '/api/analytics/cadence?window=90',
      '/api/analytics/profile?window=90',
      '/api/settings',
      '/api/sync/status',
    ]);
  });
});

describe('api.sync', () => {
  it('POSTs and returns the result', async () => {
    const fetchMock = mockFetch((url, init) => {
      expect(url).toBe('/api/sync');
      expect(init?.method).toBe('POST');
      return { ok: true, json: () => Promise.resolve({ added: 2, profile_applied: {} }) };
    });
    vi.stubGlobal('fetch', fetchMock);
    const res = await api.sync();
    expect(res.added).toBe(2);
  });

  it('surfaces the server detail on failure', async () => {
    vi.stubGlobal(
      'fetch',
      mockFetch(() => ({
        ok: false,
        status: 401,
        json: () => Promise.resolve({ detail: 'Garmin login required' }),
      })),
    );
    await expect(api.sync()).rejects.toThrow(/Garmin login required/);
  });
});

describe('api.updateSettings', () => {
  it('PUTs a JSON patch and returns updated settings', async () => {
    const fetchMock = mockFetch((url, init) => {
      expect(url).toBe('/api/settings');
      expect(init?.method).toBe('PUT');
      expect(JSON.parse(String(init?.body))).toEqual({ weight_kg: 70, sex: 'male' });
      return { ok: true, json: () => Promise.resolve({ weight_kg: 70, sex: 'male' }) };
    });
    vi.stubGlobal('fetch', fetchMock);
    const res = await api.updateSettings({ weight_kg: 70, sex: 'male' });
    expect(res.weight_kg).toBe(70);
  });

  it('throws on a failed PUT', async () => {
    vi.stubGlobal(
      'fetch',
      mockFetch(() => ({ ok: false, status: 422 })),
    );
    await expect(api.updateSettings({ sex: 'male' })).rejects.toThrow(/422/);
  });
});
