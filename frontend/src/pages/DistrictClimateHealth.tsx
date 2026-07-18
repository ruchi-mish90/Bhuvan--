import { useEffect, useMemo, useState } from 'react';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import AppLayout from '../components/layout/AppLayout';
import GlassCard from '../components/ui/GlassCard';
import Button from '../components/ui/Button';
import ErrorState from '../components/ui/ErrorState';
import { StatCardSkeleton, ChartSkeleton, TableRowSkeleton } from '../components/ui/Skeleton';
import { useDistrictHealthList, useDistrictHealthDetail } from '../hooks/useDistrictHealth';
import HistoricalTrendsPanel from '../components/widgets/HistoricalTrendsPanel';
import { cn } from '../lib/utils';
import { HealthStatus } from '../types/api';
import { HeartPulse, ShieldCheck, AlertTriangle, RefreshCw, Thermometer, Wind } from 'lucide-react';

const healthStatusStyles: Record<HealthStatus, string> = {
  excellent: 'text-sat-green border-sat-green/30 bg-sat-green/10',
  good: 'text-sat-green border-sat-green/30 bg-sat-green/10',
  moderate: 'text-sat-amber border-sat-amber/30 bg-sat-amber/10',
  poor: 'text-signal border-signal/30 bg-signal/10',
  critical: 'text-sat-red border-sat-red/30 bg-sat-red/10',
};

const healthStatusDot: Record<HealthStatus, string> = {
  excellent: 'bg-sat-green',
  good: 'bg-sat-green',
  moderate: 'bg-sat-amber',
  poor: 'bg-signal',
  critical: 'bg-sat-red',
};

const healthStatusLabel: Record<HealthStatus, string> = {
  excellent: 'Excellent',
  good: 'Good',
  moderate: 'Moderate',
  poor: 'Poor',
  critical: 'Critical',
};

function HealthBadge({ status }: { status: HealthStatus }) {
  return (
    <span className={cn('inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-mono uppercase tracking-wider', healthStatusStyles[status])}>
      <span className={cn('h-1.5 w-1.5 rounded-full', healthStatusDot[status])} />
      {healthStatusLabel[status]}
    </span>
  );
}

function ScoreBar({ label, value }: { label: string; value: number }) {
  const color = value >= 65 ? 'bg-sat-green' : value >= 40 ? 'bg-sat-amber' : 'bg-sat-red';
  return (
    <div>
      <div className="mb-1 flex items-center justify-between text-[11px] text-ink-faint">
        <span>{label}</span>
        <span className="font-mono text-ink-muted">{value.toFixed(0)}</span>
      </div>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/5">
        <div className={cn('h-full rounded-full', color)} style={{ width: `${Math.max(2, value)}%` }} />
      </div>
    </div>
  );
}

export default function DistrictClimateHealth() {
  const [state, setState] = useState<string | undefined>(undefined);
  const [selectedId, setSelectedId] = useState<string | undefined>(undefined);

  const { data, isLoading, isError, refetch, isFetching } = useDistrictHealthList(state ? { state } : undefined);
  const detail = useDistrictHealthDetail(selectedId);

  const states = useMemo(
    () => Array.from(new Set((data?.districts ?? []).map((d) => d.state))).sort(),
    [data]
  );

  useEffect(() => {
    if (!selectedId && data?.most_critical_district) {
      setSelectedId(data.most_critical_district.district_id);
    }
  }, [data, selectedId]);

  if (isError) {
    return (
      <AppLayout title="District Climate Health">
        <ErrorState onRetry={() => refetch()} message="Could not reach the district health service. The backend API may be offline." />
      </AppLayout>
    );
  }

  return (
    <AppLayout title="District Climate Health">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-2xl text-sm text-ink-muted">
          A composite 0–100 score per district blending temperature comfort, air quality, disaster-risk
          exposure, and active alerts. Lower scores surface districts that need attention first.
        </p>
        <div className="flex items-center gap-2">
          <select
            value={state ?? ''}
            onChange={(e) => setState(e.target.value || undefined)}
            className="rounded-lg border border-glass-border bg-void-800 px-3 py-2 text-sm text-ink-primary focus:outline-none focus:ring-1 focus:ring-signal/50"
          >
            <option value="">All states</option>
            {states.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          <Button variant="secondary" size="sm" icon={<RefreshCw size={14} className={isFetching ? 'animate-spin' : ''} />} onClick={() => refetch()}>
            Refresh
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        {isLoading ? (
          <>
            <StatCardSkeleton />
            <StatCardSkeleton />
            <StatCardSkeleton />
          </>
        ) : (
          <>
            <GlassCard className="flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-telemetry/30 bg-telemetry/10 text-telemetry">
                  <HeartPulse size={16} />
                </div>
              </div>
              <p className="label-eyebrow">National Avg. Health Score</p>
              <p className="font-display text-2xl font-semibold text-ink-primary">
                {data?.national_avg_health_score ?? 0}<span className="ml-1 text-sm text-ink-muted">/ 100</span>
              </p>
              <p className="text-[11px] text-ink-faint">Across {data?.districts.length ?? 0} monitored districts</p>
            </GlassCard>

            <GlassCard className="flex flex-col gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-sat-green/30 bg-sat-green/10 text-sat-green">
                <ShieldCheck size={16} />
              </div>
              <p className="label-eyebrow">Healthiest District</p>
              <p className="font-display text-lg font-semibold text-ink-primary">
                {data?.healthiest_district?.district_name ?? '—'}
              </p>
              <p className="text-[11px] text-ink-faint">
                {data?.healthiest_district ? `${data.healthiest_district.state} · Score ${data.healthiest_district.health_score}` : 'No data yet'}
              </p>
            </GlassCard>

            <GlassCard className="flex flex-col gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-sat-red/30 bg-sat-red/10 text-sat-red">
                <AlertTriangle size={16} />
              </div>
              <p className="label-eyebrow">Most Critical District</p>
              <p className="font-display text-lg font-semibold text-ink-primary">
                {data?.most_critical_district?.district_name ?? '—'}
              </p>
              <p className="text-[11px] text-ink-faint">
                {data?.most_critical_district ? `${data.most_critical_district.state} · Score ${data.most_critical_district.health_score}` : 'No data yet'}
              </p>
            </GlassCard>
          </>
        )}
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-3">
        <GlassCard hud={false} className="xl:col-span-2">
          <p className="label-eyebrow">District Health Rankings</p>
          <p className="mb-4 font-display text-sm text-ink-primary">Sorted lowest (most critical) to highest</p>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] text-left text-sm">
              <thead>
                <tr className="border-b border-glass-border text-[11px] uppercase tracking-wider text-ink-faint">
                  <th className="pb-3 font-medium">Rank</th>
                  <th className="pb-3 font-medium">District</th>
                  <th className="pb-3 font-medium">State</th>
                  <th className="pb-3 font-medium">Score</th>
                  <th className="pb-3 font-medium">Status</th>
                  <th className="pb-3 font-medium">Alerts</th>
                </tr>
              </thead>
              <tbody>
                {isLoading &&
                  Array.from({ length: 6 }).map((_, i) => (
                    <tr key={i}><td colSpan={6}><TableRowSkeleton /></td></tr>
                  ))}
                {!isLoading && data?.districts.length === 0 && (
                  <tr>
                    <td colSpan={6} className="py-8 text-center text-sm text-ink-faint">
                      No districts with health data yet. Seed districts and ingest climate data to populate this view.
                    </td>
                  </tr>
                )}
                {!isLoading &&
                  data?.districts.map((d) => (
                    <tr
                      key={d.district_id}
                      onClick={() => setSelectedId(d.district_id)}
                      className={cn(
                        'cursor-pointer border-b border-glass-border/60 hover:bg-white/[0.03]',
                        selectedId === d.district_id && 'bg-signal/5'
                      )}
                    >
                      <td className="py-3 font-mono text-ink-faint">#{d.rank}</td>
                      <td className="py-3 font-medium text-ink-primary">{d.district_name}</td>
                      <td className="py-3 text-ink-muted">{d.state}</td>
                      <td className="py-3">
                        <div className="flex items-center gap-2">
                          <div className="h-1.5 w-16 overflow-hidden rounded-full bg-white/5">
                            <div className={cn('h-full rounded-full', healthStatusDot[d.health_status])} style={{ width: `${d.health_score}%` }} />
                          </div>
                          <span className="font-mono text-xs text-ink-muted">{d.health_score}</span>
                        </div>
                      </td>
                      <td className="py-3"><HealthBadge status={d.health_status} /></td>
                      <td className="py-3 font-mono text-ink-muted">{d.active_alerts_count}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </GlassCard>

        <div className="flex flex-col gap-4">
          {!selectedId || detail.isLoading ? (
            <ChartSkeleton height={200} />
          ) : detail.isError || !detail.data ? (
            <ErrorState title="No detail available" message="Select a district from the table to inspect its trend." />
          ) : (
            <>
              <GlassCard>
                <p className="label-eyebrow">{detail.data.district_name}</p>
                <p className="mb-3 font-display text-sm text-ink-primary">{detail.data.state} · 30-day health trend</p>
                <ResponsiveContainer width="100%" height={160}>
                  <AreaChart data={detail.data.trend} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
                    <defs>
                      <linearGradient id="grad-health" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#00D9FF" stopOpacity={0.35} />
                        <stop offset="100%" stopColor="#00D9FF" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
                    <XAxis dataKey="date" stroke="#5A6478" fontSize={10} tickLine={false} axisLine={false} />
                    <YAxis domain={[0, 100]} stroke="#5A6478" fontSize={10} tickLine={false} axisLine={false} />
                    <Tooltip contentStyle={{ background: '#0D1420', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 12 }} labelStyle={{ color: '#8B97AC' }} />
                    <Area type="monotone" dataKey="health_score" name="Health Score" stroke="#00D9FF" strokeWidth={2} fill="url(#grad-health)" />
                  </AreaChart>
                </ResponsiveContainer>
              </GlassCard>

              <GlassCard>
                <p className="label-eyebrow mb-3">Score Breakdown</p>
                <div className="space-y-3">
                  <ScoreBar label="Temperature comfort" value={detail.data.temperature_score} />
                  <ScoreBar label="Air quality" value={detail.data.air_quality_score} />
                  <ScoreBar label="Disaster resilience" value={detail.data.resilience_score} />
                  <ScoreBar label="Alert status" value={detail.data.alert_score} />
                </div>
                <div className="mt-4 flex items-center justify-between border-t border-glass-border pt-3 text-xs text-ink-muted">
                  <span className="flex items-center gap-1.5"><Thermometer size={13} /> Dominant risk</span>
                  <span className="font-mono uppercase text-ink-primary">{detail.data.dominant_risk_type} · {detail.data.dominant_risk_score}</span>
                </div>
                {!detail.data.has_data && (
                  <div className="mt-3 flex items-center gap-1.5 text-[11px] text-sat-amber">
                    <Wind size={12} /> Limited climate data — scores use neutral defaults
                  </div>
                )}
              </GlassCard>
            </>
          )}
        </div>
      </div>

      {selectedId && (
        <div className="mt-4">
          <HistoricalTrendsPanel districtId={selectedId} />
        </div>
      )}
    </AppLayout>
  );
}
