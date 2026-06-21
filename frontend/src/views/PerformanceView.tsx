import { api } from '../api/client';
import { CadenceChart } from '../components/CadenceChart';
import { EfTrendChart } from '../components/EfTrendChart';
import { FtpTrendChart } from '../components/FtpTrendChart';
import { PmcChart } from '../components/PmcChart';
import { PowerCurveChart } from '../components/PowerCurveChart';
import { StatCard } from '../components/StatCard';
import { formatBpm, formatWatts, formatWPrime } from '../lib/format';
import { useApi, useRefreshKey } from '../lib/useApi';

export function PerformanceView() {
  const refreshKey = useRefreshKey();
  const { data, error } = useApi(
    () => Promise.all([api.ftp(), api.powerCurve(), api.lthr(), api.cadence(), api.load()]),
    [refreshKey],
  );

  if (error) return <p className="error">Could not load performance data: {error}</p>;
  if (!data) return <p className="empty">Loading…</p>;
  const [ftp, powerCurve, lthr, cadence, load] = data;
  const lastPmc = load.pmc.at(-1);
  const ftpSub =
    ftp.current.method === 'cp_model'
      ? `CP model, r²=${ftp.current.r_squared ?? '–'}`
      : ftp.current.method === 'p20'
        ? '95% of 20-min best'
        : 'no estimate yet';

  return (
    <>
      <section className="stat-grid">
        <StatCard
          label="Estimated FTP"
          value={formatWatts(ftp.ftp_override ?? ftp.current.ftp_w)}
          sub={ftp.ftp_override ? 'manual override' : ftpSub}
          accent="orange"
        />
        <StatCard
          label="W′ (anaerobic capacity)"
          value={formatWPrime(ftp.current.w_prime_j)}
          sub="from CP model"
          accent="blue"
        />
        <StatCard
          label="Threshold HR"
          value={formatBpm(lthr.lthr_override ?? lthr.lthr_bpm)}
          sub={lthr.lthr_override ? 'manual override' : '95% of 20-min best HR'}
          accent="red"
        />
        <StatCard
          label="Form (TSB)"
          value={lastPmc ? lastPmc.tsb.toFixed(0) : '–'}
          sub={
            lastPmc
              ? `Fitness ${lastPmc.ctl.toFixed(0)} · Fatigue ${lastPmc.atl.toFixed(0)}`
              : 'no load data'
          }
          accent="green"
        />
      </section>

      <section className="panel">
        <h2>
          FTP trend{' '}
          <span className="hint">
            (estimate recomputed per ride over trailing {ftp.window_days} days)
          </span>
        </h2>
        <FtpTrendChart data={ftp} />
      </section>

      <div className="panel-row">
        <section className="panel">
          <h2>Power duration curve</h2>
          <PowerCurveChart data={powerCurve} />
        </section>
        <section className="panel">
          <h2>Cadence efficiency</h2>
          <CadenceChart data={cadence} />
        </section>
      </div>

      <div className="panel-row">
        <section className="panel">
          <h2>Fitness &amp; freshness</h2>
          <PmcChart data={load} />
        </section>
        <section className="panel">
          <h2>Aerobic efficiency trend</h2>
          <EfTrendChart data={lthr} />
        </section>
      </div>
    </>
  );
}
