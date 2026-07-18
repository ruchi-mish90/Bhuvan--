import { useMemo } from 'react';
import AppLayout from '../components/layout/AppLayout';
import GlassCard from '../components/ui/GlassCard';
import StatCard from '../components/ui/StatCard';
import Badge from '../components/ui/Badge';
import ErrorState from '../components/ui/ErrorState';
import RiskBarChart from '../components/charts/RiskBarChart';
import IndiaMap from '../components/widgets/IndiaMap';
import { StatCardSkeleton, ChartSkeleton } from '../components/ui/Skeleton';
import { useDashboardOverview, useDashboardAlerts } from '../hooks/useDashboard';
import { useDistrictHealthList } from '../hooks/useDistrictHealth';
import { useCurrentClimate } from '../hooks/useClimate';
import { useDistricts } from '../hooks/useDistricts';
import { useAllDisasterOverviews } from '../hooks/useDisaster';
import { DistrictReading, Severity, StatMetric } from '../types';
import { RiskLevel } from '../types/api';
import { ArrowUpRight, Clock } from 'lucide-react';

const healthStatusToSeverity: Record<string, Severity> = {
  excellent: 'nominal',
  good: 'nominal',
  moderate: 'watch',
  poor: 'warning',
  critical: 'critical',
};

const riskLevelToSeverity: Record<RiskLevel, Severity> = {
  low: 'nominal',
  moderate: 'watch',
  high: 'warning',
  severe: 'critical',
};

export default function Dashboard() {
  const overview = useDashboardOverview();
  const dashboardAlerts = useDashboardAlerts();
  const health = useDistrictHealthList();
  const climate = useCurrentClimate();
  const districts = useDistricts();
  const disasters = useAllDisasterOverviews();

  const loading = overview.isLoading || health.isLoading || climate.isLoading || districts.isLoading;
  const hasError = overview.isError || health.isError;

  const climateByDistrict = useMemo(() => {
    const map = new Map<string, NonNullable<typeof climate.data>[number]>();
    (climate.data ?? []).forEach((c) => map.set(c.district_id, c));
    return map;
  }, [climate.data]);

  const districtGeoIndex = useMemo(() => {
    const map = new Map<string, NonNullable<typeof districts.data>[number]>();
    (districts.data ?? []).forEach((d) => map.set(d.id, d));
    return map;
  }, [districts.data]);

  const districtReadings: DistrictReading[] = useMemo(() => {
    return (health.data?.districts ?? []).map((d) => {
      const c = climateByDistrict.get(d.district_id);
      const geo = districtGeoIndex.get(d.district_id);
      return {
        id: d.district_id,
        district: d.district_name,
        state: d.state,
        // Fall back to India's centroid only if this district is genuinely
        // missing from the districts table (shouldn't normally happen).
        lat: geo?.latitude ?? 22.5,
        lng: geo?.longitude ?? 80.5,
        tempAnomaly: c?.temperature_avg_c ?? 0,
        aqi: c?.air_quality_index ?? 0,
        rainfallDeviation: c?.precipitation_mm ?? 0,
        riskIndex: Math.round(100 - d.health_score),
        severity: healthStatusToSeverity[d.health_status] ?? 'nominal',
      };
    });
  }, [health.data, climateByDistrict, districtGeoIndex]);

  const stateSummaries = useMemo(() => {
    const byState = new Map<string, number[]>();
    (health.data?.districts ?? []).forEach((d) => {
      const arr = byState.get(d.state) ?? [];
      arr.push(100 - d.health_score);
      byState.set(d.state, arr);
    });
    return Array.from(byState.entries())
      .map(([state, vals]) => ({ state, avgRisk: Math.round(vals.reduce((a, b) => a + b, 0) / vals.length) }))
      .sort((a, b) => b.avgRisk - a.avgRisk)
      .slice(0, 10);
  }, [health.data]);

  const disasterRiskByType = useMemo(
    () =>
      disasters.data.map((d) => ({
        state: d.type[0].toUpperCase() + d.type.slice(1),
        avgRisk: Math.round(d.overview?.national_risk_score ?? 0),
      })),
    [disasters.data]
  );

  const stats: StatMetric[] = useMemo(() => {
    if (!overview.data) return [];
    const topRisk = overview.data.highest_risk_districts[0];
    return [
      {
        id: 'districts',
        label: 'Districts Monitored',
        value: String(overview.data.total_districts_monitored),
        icon: 'Building2',
        severity: 'nominal',
      },
      {
        id: 'alerts',
        label: 'Active Alerts',
        value: String(overview.data.active_alerts_count),
        icon: 'AlertTriangle',
        severity: overview.data.active_alerts_count > 0 ? 'warning' : 'nominal',
      },
      {
        id: 'avg-health',
        label: 'Avg. Health Score',
        value: String(health.data?.national_avg_health_score ?? '—'),
        unit: '/ 100',
        icon: 'HeartPulse',
        severity: 'nominal',
      },
      {
        id: 'top-risk',
        label: 'Highest Risk District',
        value: topRisk?.district_name || '—',
        icon: 'Activity',
        severity: 'critical',
      },
    ];
  }, [overview.data, health.data]);

  if (hasError) {
    return (
      <AppLayout title="Mission Dashboard">
        <ErrorState onRetry={() => { overview.refetch(); health.refetch(); }} message="Could not reach the backend API. Confirm the FastAPI server is running and reachable." />
      </AppLayout>
    );
  }

  return (
    <AppLayout title="Mission Dashboard">
      {/* Stats row */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {loading
          ? Array.from({ length: 4 }).map((_, i) => <StatCardSkeleton key={i} />)
          : stats.map((s, i) => <StatCard key={s.id} stat={s} delay={i * 0.05} />)}
      </div>

      {/* Main grid */}
      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-3">
        <div className="xl:col-span-2">
          {disasters.isLoading ? (
            <ChartSkeleton height={300} />
          ) : (
            <GlassCard className="h-full">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <p className="label-eyebrow">National Risk Score by Hazard</p>
                  <p className="font-display text-sm text-ink-primary">Live heuristic risk scores, flood / cyclone / drought / heatwave</p>
                </div>
              </div>
              <RiskBarChart data={disasterRiskByType} height={300} />
            </GlassCard>
          )}
        </div>

        <GlassCard>
          <div className="mb-4 flex items-center justify-between">
            <div>
              <p className="label-eyebrow">Live Alerts</p>
              <p className="font-display text-sm text-ink-primary">Active watch list</p>
            </div>
          </div>
          <div className="flex max-h-[340px] flex-col gap-3 overflow-y-auto pr-1">
            {dashboardAlerts.isLoading && <p className="text-xs text-ink-faint">Loading alerts…</p>}
            {!dashboardAlerts.isLoading && (dashboardAlerts.data?.alerts.length ?? 0) === 0 && (
              <p className="text-xs text-ink-faint">No active alerts right now.</p>
            )}
            {dashboardAlerts.data?.alerts.slice(0, 5).map((a) => (
              <div key={a.id} className="rounded-lg border border-glass-border bg-white/[0.02] p-3">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-medium leading-snug text-ink-primary">{a.title}</p>
                  <Badge severity={riskLevelToSeverity[a.severity as RiskLevel] ?? 'watch'} className="shrink-0" />
                </div>
                <p className="mt-1 flex items-center gap-1 text-[11px] text-ink-faint">
                  <Clock size={10} /> {a.disaster_type}
                </p>
              </div>
            ))}
          </div>
        </GlassCard>
      </div>

      {/* Map + district risk */}
      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-3">
        <GlassCard className="xl:col-span-2" hud={false}>
          <div className="mb-4 flex items-center justify-between">
            <div>
              <p className="label-eyebrow">India — District Risk Map</p>
              <p className="font-display text-sm text-ink-primary">{districtReadings.length} districts monitored</p>
            </div>
          </div>
          <div className="h-[360px]">
            {loading ? <ChartSkeleton height={360} /> : <IndiaMap data={districtReadings} />}
          </div>
        </GlassCard>

        <GlassCard>
          <p className="label-eyebrow">State-wise Avg. Risk Index</p>
          <p className="mb-4 font-display text-sm text-ink-primary">Derived from district health scores</p>
          {loading ? <ChartSkeleton height={330} /> : <RiskBarChart data={stateSummaries} height={330} />}
        </GlassCard>
      </div>

      <div className="mt-4">
        <GlassCard>
          <div className="mb-4 flex items-center justify-between">
            <div>
              <p className="label-eyebrow">Highest Risk Districts</p>
              <p className="font-display text-sm text-ink-primary">From the latest forecast run, across all hazards</p>
            </div>
            <span className="hidden items-center gap-1 rounded-full border border-telemetry/30 bg-telemetry/10 px-2.5 py-1 font-mono text-[11px] text-telemetry sm:flex">
              <ArrowUpRight size={12} /> Live from /dashboard/overview
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[480px] text-left text-sm">
              <thead>
                <tr className="border-b border-glass-border text-[11px] uppercase tracking-wider text-ink-faint">
                  <th className="pb-3 font-medium">District</th>
                  <th className="pb-3 font-medium">State</th>
                  <th className="pb-3 font-medium">Risk Score</th>
                  <th className="pb-3 font-medium">Level</th>
                </tr>
              </thead>
              <tbody>
                {(overview.data?.highest_risk_districts ?? []).map((r) => (
                  <tr key={r.district_id} className="border-b border-glass-border/60">
                    <td className="py-3 font-medium text-ink-primary">{r.district_name || '—'}</td>
                    <td className="py-3 text-ink-muted">{r.state || '—'}</td>
                    <td className="py-3 font-mono text-ink-muted">{r.risk_score}</td>
                    <td className="py-3 capitalize text-ink-muted">{r.risk_level}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </GlassCard>
      </div>
    </AppLayout>
  );
}
