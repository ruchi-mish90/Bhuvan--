import { useState } from 'react';
import { BarChart, Bar, LineChart, Line, AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import GlassCard from '../ui/GlassCard';
import { ChartSkeleton } from '../ui/Skeleton';
import ErrorState from '../ui/ErrorState';
import { cn } from '../../lib/utils';
import { useHistoricalTrends } from '../../hooks/useHistoricalTrends';
import { HistoricalEpisode } from '../../types/api';
import { CloudRain, Thermometer, Wind, Waves, Flame, Sprout, History } from 'lucide-react';

type Metric = 'rainfall' | 'temperature' | 'aqi';

const METRIC_CONFIG: Record<Metric, { label: string; unit: string; color: string; gradId: string }> = {
  rainfall: { label: 'Rainfall Trend', unit: 'mm', color: '#00D9FF', gradId: 'grad-rainfall' },
  temperature: { label: 'Temperature Trend', unit: '°C', color: '#FF6B35', gradId: 'grad-temperature' },
  aqi: { label: 'AQI Trend', unit: 'AQI', color: '#B084F5', gradId: 'grad-aqi' },
};

function EpisodeList({
  title,
  icon,
  episodes,
  unit,
  emptyLabel,
}: {
  title: string;
  icon: React.ReactNode;
  episodes: HistoricalEpisode[];
  unit: string;
  emptyLabel: string;
}) {
  return (
    <GlassCard>
      <p className="label-eyebrow mb-3 flex items-center gap-1.5">
        {icon}
        {title}
      </p>
      {episodes.length === 0 ? (
        <p className="py-4 text-center text-xs text-ink-faint">{emptyLabel}</p>
      ) : (
        <div className="max-h-56 space-y-2 overflow-y-auto pr-1">
          {episodes.map((ep) => (
            <div
              key={`${ep.start_date}-${ep.end_date}`}
              className="flex items-center justify-between rounded-lg border border-glass-border bg-white/[0.02] px-3 py-2 text-xs"
            >
              <div>
                <p className="text-ink-primary">
                  {ep.start_date === ep.end_date ? ep.start_date : `${ep.start_date} → ${ep.end_date}`}
                </p>
                <p className="mt-0.5 text-[10px] text-ink-faint">
                  {ep.duration_days} day{ep.duration_days !== 1 ? 's' : ''}
                </p>
              </div>
              <span className="font-mono text-ink-muted">
                {ep.peak_value}
                {unit}
              </span>
            </div>
          ))}
        </div>
      )}
    </GlassCard>
  );
}

/**
 * Historical Trends module: Rainfall / Temperature / AQI trend charts plus
 * Flood / Heatwave / Drought event history for one district -- all derived
 * from this district's own real ingested climate data (see
 * app/services/historical_trends_service.py). Renders nothing invented:
 * an empty section with a plain explanation shows up wherever the
 * underlying data genuinely doesn't exist yet, rather than a chart that
 * looks populated.
 */
export default function HistoricalTrendsPanel({ districtId }: { districtId?: string }) {
  const [metric, setMetric] = useState<Metric>('rainfall');
  const { data, isLoading, isError, refetch } = useHistoricalTrends(districtId);

  if (!districtId) return null;

  if (isLoading) {
    return (
      <GlassCard>
        <p className="label-eyebrow mb-3 flex items-center gap-1.5"><History size={12} /> Historical Trends</p>
        <ChartSkeleton height={220} />
      </GlassCard>
    );
  }

  if (isError || !data) {
    return (
      <GlassCard>
        <ErrorState onRetry={() => refetch()} title="Could not load historical trends" message="The historical trends service may be offline." />
      </GlassCard>
    );
  }

  if (!data.data_available) {
    return (
      <GlassCard>
        <p className="label-eyebrow mb-2 flex items-center gap-1.5"><History size={12} /> Historical Trends</p>
        <p className="text-sm text-ink-faint">{data.note}</p>
      </GlassCard>
    );
  }

  const config = METRIC_CONFIG[metric];
  const series = metric === 'rainfall' ? data.rainfall_trend : metric === 'temperature' ? data.temperature_trend : data.aqi_trend;

  return (
    <div className="flex flex-col gap-4">
      <GlassCard>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <p className="label-eyebrow flex items-center gap-1.5"><History size={12} /> Historical Trends</p>
          <span className="font-mono text-[10px] uppercase tracking-wider text-ink-faint">
            {data.resolution} · {data.record_count} readings · {data.date_range?.start} → {data.date_range?.end}
          </span>
        </div>

        <div className="mb-4 inline-flex rounded-lg border border-glass-border bg-white/[0.02] p-1">
          {(['rainfall', 'temperature', 'aqi'] as Metric[]).map((m) => (
            <button
              key={m}
              onClick={() => setMetric(m)}
              className={cn(
                'flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors',
                metric === m ? 'bg-telemetry/15 text-telemetry' : 'text-ink-muted hover:text-ink-primary'
              )}
            >
              {m === 'rainfall' && <CloudRain size={13} />}
              {m === 'temperature' && <Thermometer size={13} />}
              {m === 'aqi' && <Wind size={13} />}
              {METRIC_CONFIG[m].label}
            </button>
          ))}
        </div>

        {series.length === 0 ? (
          <div className="flex h-[220px] items-center justify-center text-sm text-ink-faint">
            No {metric} readings available for this district yet.
          </div>
        ) : metric === 'rainfall' ? (
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={series} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
              <XAxis dataKey="date" stroke="#5A6478" fontSize={10} tickLine={false} axisLine={false} />
              <YAxis stroke="#5A6478" fontSize={10} tickLine={false} axisLine={false} />
              <Tooltip
                contentStyle={{ background: '#0D1420', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 12 }}
                labelStyle={{ color: '#8B97AC' }}
                formatter={(v: any) => [`${v} mm`, 'Rainfall']}
              />
              <Bar dataKey="value" fill={config.color} radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        ) : metric === 'temperature' ? (
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={series} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
              <XAxis dataKey="date" stroke="#5A6478" fontSize={10} tickLine={false} axisLine={false} />
              <YAxis stroke="#5A6478" fontSize={10} tickLine={false} axisLine={false} />
              <Tooltip
                contentStyle={{ background: '#0D1420', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 12 }}
                labelStyle={{ color: '#8B97AC' }}
                formatter={(v: any) => [`${v}°C`, 'Avg. temperature']}
              />
              <Line type="monotone" dataKey="value" stroke={config.color} strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <ResponsiveContainer width="100%" height={220}>
            <AreaChart data={series} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
              <defs>
                <linearGradient id={config.gradId} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={config.color} stopOpacity={0.35} />
                  <stop offset="100%" stopColor={config.color} stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
              <XAxis dataKey="date" stroke="#5A6478" fontSize={10} tickLine={false} axisLine={false} />
              <YAxis stroke="#5A6478" fontSize={10} tickLine={false} axisLine={false} />
              <Tooltip
                contentStyle={{ background: '#0D1420', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 12 }}
                labelStyle={{ color: '#8B97AC' }}
                formatter={(v: any) => [v, 'AQI']}
              />
              <Area type="monotone" dataKey="value" stroke={config.color} strokeWidth={2} fill={`url(#${config.gradId})`} />
            </AreaChart>
          </ResponsiveContainer>
        )}

        <p className="mt-3 text-[10px] leading-relaxed text-ink-faint">{data.note}</p>
      </GlassCard>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <EpisodeList
          title="Flood History"
          icon={<Waves size={12} />}
          episodes={data.flood_history}
          unit="mm"
          emptyLabel="No heavy-rainfall episodes found in the available history."
        />
        <EpisodeList
          title="Heatwave History"
          icon={<Flame size={12} />}
          episodes={data.heatwave_history}
          unit="°C"
          emptyLabel="No heatwave episodes found in the available history."
        />
        <EpisodeList
          title="Drought Events"
          icon={<Sprout size={12} />}
          episodes={data.drought_events}
          unit="mm"
          emptyLabel="No sustained dry-spell episodes found in the available history."
        />
      </div>
    </div>
  );
}
