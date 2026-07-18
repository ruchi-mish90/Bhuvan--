import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import AppLayout from '../components/layout/AppLayout';
import GlassCard from '../components/ui/GlassCard';
import ErrorState from '../components/ui/ErrorState';
import { ChartSkeleton, TableRowSkeleton } from '../components/ui/Skeleton';
import AnomalyChart from '../components/charts/AnomalyChart';
import DistrictHeatmap from '../components/widgets/DistrictHeatmap';
import Badge from '../components/ui/Badge';
import { useDistricts } from '../hooks/useDistricts';
import { useCurrentClimate, useClimateAsOf, useClimateDataRange } from '../hooks/useClimate';
import { useDistrictHealthList } from '../hooks/useDistrictHealth';
import { fetchClimateHistory } from '../hooks/useClimate';
import { useQuery } from '@tanstack/react-query';
import { DistrictReading, Severity } from '../types';
import { severityDot, cn } from '../lib/utils';
import { Thermometer, Droplets, Wind, Bot } from 'lucide-react';

const tabs = [
  { id: 'temp', label: 'Temperature', icon: Thermometer, metric: 'temperature_avg_c' as const, color: '#FF6B35', unit: '°C' },
  { id: 'rain', label: 'Rainfall', icon: Droplets, metric: 'precipitation_mm' as const, color: '#00D9FF', unit: 'mm' },
  { id: 'aqi', label: 'Air Quality', icon: Wind, metric: 'air_quality_index' as const, color: '#6EE7B7', unit: 'AQI' },
];

const healthStatusToSeverity: Record<string, Severity> = {
  excellent: 'nominal',
  good: 'nominal',
  moderate: 'watch',
  poor: 'warning',
  critical: 'critical',
};

export default function ClimateMonitor() {
  const [tab, setTab] = useState('temp');
  const [searchParams] = useSearchParams();
  const [focusDistrictId, setFocusDistrictId] = useState<string | undefined>(
    searchParams.get('district') ?? undefined
  );

  const districts = useDistricts();
  const dataRange = useClimateDataRange();

  // dayOffset counts days back from the real latest date in the DB
  // (0 = latest/live). Mirrors Digital Twin's timeline, bounded by the
  // actual backfilled date range rather than a fixed decorative range.
  const [dayOffset, setDayOffset] = useState(0);
  const selectedDate = useMemo(() => {
    if (!dataRange.data?.max_date) return undefined;
    const d = new Date(dataRange.data.max_date);
    d.setDate(d.getDate() - dayOffset);
    return d.toISOString().slice(0, 10);
  }, [dataRange.data?.max_date, dayOffset]);
  const isLatest = dayOffset === 0;

  const liveClimate = useCurrentClimate();
  const asOfClimate = useClimateAsOf(!isLatest ? selectedDate : undefined);
  // At the latest position, use the live-refreshing "current" query;
  // scrubbing back uses the as-of-date query for real historical data.
  const climate = isLatest ? liveClimate : asOfClimate;

  const health = useDistrictHealthList();

  // If the search bar linked here with ?district=<id>, honor it once districts
  // have loaded (covers the case where this param arrives before data does).
  useEffect(() => {
    const paramId = searchParams.get('district');
    if (paramId && districts.data?.some((d) => d.id === paramId)) {
      setFocusDistrictId(paramId);
    }
  }, [searchParams, districts.data]);

  useEffect(() => {
    if (!focusDistrictId && districts.data && districts.data.length > 0) {
      setFocusDistrictId(districts.data[0].id);
    }
  }, [districts.data, focusDistrictId]);

  const history = useQuery({
    queryKey: ['climate', 'history-raw', focusDistrictId],
    queryFn: () => fetchClimateHistory(focusDistrictId as string),
    enabled: Boolean(focusDistrictId),
  });

  const activeTab = tabs.find((t) => t.id === tab)!;

  const trendSeries = useMemo(() => {
    if (!history.data) return [];
    return [
      {
        id: tab,
        name: activeTab.label,
        unit: activeTab.unit,
        color: activeTab.color,
        data: history.data.map((h) => ({
          date: h.record_date,
          // Leave missing readings as null rather than 0 -- 0 would read as
          // a real "excellent air quality" value instead of "no data".
          value: (h as any)[activeTab.metric] ?? null,
        })),
      },
    ];
  }, [history.data, tab, activeTab]);

  const healthByDistrict = useMemo(() => {
    const map = new Map<string, number>();
    (health.data?.districts ?? []).forEach((d) => map.set(d.district_id, d.health_score));
    return map;
  }, [health.data]);

  const districtReadings: DistrictReading[] = useMemo(() => {
    const districtIndex = new Map((districts.data ?? []).map((d) => [d.id, d]));
    return (climate.data ?? []).map((c) => {
      const d = districtIndex.get(c.district_id);
      const healthScore = healthByDistrict.get(c.district_id) ?? 60;
      const statusEntry = health.data?.districts.find((h) => h.district_id === c.district_id);
      return {
        id: c.district_id,
        district: c.district_name,
        state: d?.state ?? '',
        lat: d?.latitude ?? 22.5,
        lng: d?.longitude ?? 80.5,
        tempAnomaly: c.temperature_avg_c ?? 0,
        // Null = no AQI reading yet; keep it null rather than 0, since
        // 0 AQI reads as "pristine air quality", a materially false claim.
        aqi: c.air_quality_index ?? null,
        rainfallDeviation: c.precipitation_mm ?? 0,
        riskIndex: Math.round(100 - healthScore),
        severity: healthStatusToSeverity[statusEntry?.health_status ?? 'good'] ?? 'nominal',
        population: d?.population ?? undefined,
      };
    });
  }, [climate.data, districts.data, healthByDistrict, health.data]);

  const sorted = [...districtReadings].sort((a, b) => b.riskIndex - a.riskIndex);
  const isLoading = districts.isLoading || climate.isLoading || health.isLoading;
  const isError = districts.isError || climate.isError || health.isError;

  if (isError) {
    return (
      <AppLayout title="Climate Monitor">
        <ErrorState onRetry={() => { districts.refetch(); climate.refetch(); health.refetch(); }} message="Could not reach the climate telemetry API." />
      </AppLayout>
    );
  }

  return (
    <AppLayout title="Climate Monitor">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {tabs.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={cn(
                'flex items-center gap-2 rounded-lg border px-4 py-2 text-sm font-medium transition-colors',
                tab === t.id ? 'border-signal/40 bg-signal/10 text-signal' : 'border-glass-border text-ink-muted hover:text-ink-primary'
              )}
            >
              <t.icon size={15} /> {t.label}
            </button>
          ))}
        </div>
        <select
          value={focusDistrictId ?? ''}
          onChange={(e) => setFocusDistrictId(e.target.value)}
          className="rounded-lg border border-glass-border bg-void-800 px-3 py-2 text-sm text-ink-primary focus:outline-none focus:ring-1 focus:ring-signal/50"
        >
          {(districts.data ?? []).map((d) => (
            <option key={d.id} value={d.id}>{d.name}, {d.state}</option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <GlassCard className="xl:col-span-2">
          <p className="label-eyebrow">{(districts.data ?? []).find((d) => d.id === focusDistrictId)?.name ?? 'Selected district'}</p>
          <p className="mb-1 font-display text-sm text-ink-primary">
            {activeTab.label} ({activeTab.unit}), last 30 days
          </p>
          {(() => {
            const points = trendSeries[0]?.data ?? [];
            const realCount = points.filter((p) => p.value !== null && p.value !== undefined).length;
            // AQI in particular only carries one real reading per fetch (no
            // historical backfill), so call that out explicitly rather than
            // leaving an unexplained near-empty chart.
            if (realCount > 0 && realCount <= 2 && points.length > realCount) {
              return (
                <p className="mb-3 text-xs text-ink-faint">
                  Only {realCount === 1 ? 'the most recent reading is' : `${realCount} recent readings are`} available for {activeTab.label.toLowerCase()} —
                  historical backfill isn't provided by the data source for this metric.
                </p>
              );
            }
            return <div className="mb-4" />;
          })()}
          {history.isLoading || !history.data ? <ChartSkeleton height={300} /> : <AnomalyChart series={trendSeries} height={300} />}
        </GlassCard>

        <div className="flex flex-col gap-4">
          {/* Bounded by the actual earliest/latest record_date in climate_data
              (via /climate/data-range), driving a real /climate/as-of query
              per position -- same pattern as Digital Twin's timeline. */}
          <GlassCard>
            <div className="mb-2 flex items-center justify-between">
              <div>
                <p className="label-eyebrow">Temporal Playback</p>
                <p className="font-display text-sm text-ink-primary">Climate reconstruction timeline</p>
              </div>
              <span className="flex items-center gap-1.5 rounded-full border border-signal/30 bg-signal/10 px-2.5 py-1 font-mono text-[11px] text-signal">
                <Bot size={12} /> {isLatest ? 'Live' : selectedDate}
              </span>
            </div>
            {dataRange.data && dataRange.data.total_days > 1 ? (
              <>
                <input
                  type="range"
                  min={0}
                  max={dataRange.data.total_days - 1}
                  step={1}
                  value={dayOffset}
                  onChange={(e) => setDayOffset(Number(e.target.value))}
                  className="w-full accent-signal"
                />
                <div className="mt-2 flex justify-between font-mono text-[10px] text-ink-faint">
                  <span>{dataRange.data.min_date}</span>
                  <span>{dataRange.data.max_date} (latest)</span>
                </div>
              </>
            ) : (
              <p className="py-2 text-xs text-ink-faint">
                Not enough historical data backfilled yet to scrub through time -- run{' '}
                <code className="rounded bg-white/5 px-1 py-0.5">scripts/backfill_climate.py</code> with a wider date
                range to enable this.
              </p>
            )}
          </GlassCard>
          <GlassCard>
            <p className="label-eyebrow">Reading Legend</p>
            <div className="mt-3 space-y-2 text-xs text-ink-muted">
              <p>Values are the latest daily readings ingested from NASA POWER and ground/AQI sensors per district. Risk index is derived from the District Climate Health score (100 − health score).</p>
            </div>
          </GlassCard>
        </div>
      </div>

      <div className="mt-4">
        <GlassCard hud={false}>
          <p className="label-eyebrow">District Anomaly Heatmap</p>
          <p className="mb-4 font-display text-sm text-ink-primary">{districtReadings.length} districts with current climate data</p>
          {isLoading ? <ChartSkeleton height={160} /> : <DistrictHeatmap data={districtReadings} />}
        </GlassCard>
      </div>

      <div className="mt-4">
        <GlassCard hud={false}>
          <p className="label-eyebrow">District-wise Analytics</p>
          <p className="mb-4 font-display text-sm text-ink-primary">Sorted by risk index</p>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-sm">
              <thead>
                <tr className="border-b border-glass-border text-[11px] uppercase tracking-wider text-ink-faint">
                  <th className="pb-3 font-medium">District</th>
                  <th className="pb-3 font-medium">State</th>
                  <th className="pb-3 font-medium">Temp (°C)</th>
                  <th className="pb-3 font-medium">AQI</th>
                  <th className="pb-3 font-medium">Rainfall (mm)</th>
                  <th className="pb-3 font-medium">Risk</th>
                  <th className="pb-3 font-medium">Status</th>
                </tr>
              </thead>
              <tbody>
                {isLoading && Array.from({ length: 5 }).map((_, i) => <tr key={i}><td colSpan={7}><TableRowSkeleton /></td></tr>)}
                {!isLoading && sorted.length === 0 && (
                  <tr><td colSpan={7} className="py-8 text-center text-ink-faint">No climate data ingested yet.</td></tr>
                )}
                {!isLoading && sorted.map((d) => (
                  <tr key={d.id} className="border-b border-glass-border/60 hover:bg-white/[0.02]">
                    <td className="py-3 font-medium text-ink-primary">{d.district}</td>
                    <td className="py-3 text-ink-muted">{d.state}</td>
                    <td className="py-3 font-mono text-ink-muted">{d.tempAnomaly.toFixed(1)}°C</td>
                    <td className="py-3 font-mono text-ink-muted">{d.aqi !== null ? Math.round(d.aqi) : '—'}</td>
                    <td className="py-3 font-mono text-ink-muted">{d.rainfallDeviation.toFixed(1)}mm</td>
                    <td className="py-3">
                      <div className="flex items-center gap-2">
                        <div className="h-1.5 w-16 overflow-hidden rounded-full bg-white/5">
                          <div className={cn('h-full rounded-full', severityDot[d.severity])} style={{ width: `${d.riskIndex}%` }} />
                        </div>
                        <span className="font-mono text-xs text-ink-muted">{d.riskIndex}</span>
                      </div>
                    </td>
                    <td className="py-3"><Badge severity={d.severity} /></td>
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
