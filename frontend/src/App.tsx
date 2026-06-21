import { useState } from 'react';
import { NavLink, Navigate, Outlet, Route, Routes } from 'react-router-dom';
import { api } from './api/client';
import type { AppContext } from './lib/useApi';
import { PerformanceView } from './views/PerformanceView';
import { ProfileView } from './views/ProfileView';
import { RideDetail } from './views/RideDetail';
import { RidesView } from './views/RidesView';

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Navigate to="/rides" replace />} />
        <Route path="/rides" element={<RidesView />} />
        <Route path="/rides/:id" element={<RideDetail />} />
        <Route path="/performance" element={<PerformanceView />} />
        <Route path="/profile" element={<ProfileView />} />
        <Route path="*" element={<Navigate to="/rides" replace />} />
      </Route>
    </Routes>
  );
}

function Layout() {
  const [refreshKey, setRefreshKey] = useState(0);
  const [syncing, setSyncing] = useState(false);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);

  const onSync = async () => {
    setSyncing(true);
    setSyncMessage(null);
    try {
      const result = await api.sync();
      const applied = result.profile_applied ?? {};
      const profileBits = [
        applied.weight_kg != null ? `weight ${applied.weight_kg} kg` : null,
        applied.sex ? `sex ${applied.sex}` : null,
      ].filter(Boolean);
      setSyncMessage(
        `Sync done: ${result.added} new ride${result.added === 1 ? '' : 's'}` +
          (result.errors.length ? `, ${result.errors.length} errors` : '') +
          (profileBits.length ? ` · imported ${profileBits.join(', ')} from Garmin` : ''),
      );
      setRefreshKey((n) => n + 1); // re-fetch the active view's data
    } catch (e) {
      setSyncMessage(e instanceof Error ? e.message : String(e));
    } finally {
      setSyncing(false);
    }
  };

  const context: AppContext = { refreshKey };

  return (
    <div className="app">
      <header className="header">
        <h1>
          cy<span className="brand-accent">lytics</span>
        </h1>
        <nav className="nav">
          <NavLink to="/rides">Rides</NavLink>
          <NavLink to="/performance">Performance</NavLink>
          <NavLink to="/profile">Profile</NavLink>
        </nav>
        <button className="sync-button" onClick={onSync} disabled={syncing}>
          {syncing ? 'Syncing…' : 'Sync Garmin'}
        </button>
      </header>
      {syncMessage && <p className="sync-message">{syncMessage}</p>}
      <Outlet context={context} />
    </div>
  );
}
