import { useEffect, useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';
import AppLayout from '../components/layout/AppLayout';
import GlassCard from '../components/ui/GlassCard';
import ErrorState from '../components/ui/ErrorState';
import { ChartSkeleton } from '../components/ui/Skeleton';
import { useSatelliteLayers, useSatelliteImages } from '../hooks/useSatellite';
import { cn } from '../lib/utils';
import { Satellite as SatIcon, Radio } from 'lucide-react';
import { motion } from 'framer-motion';

type DerivedStatus = 'active' | 'standby' | 'stale';

const statusStyle: Record<DerivedStatus, string> = {
  active: 'text-sat-green border-sat-green/30 bg-sat-green/10',
  standby: 'text-sat-amber border-sat-amber/30 bg-sat-amber/10',
  stale: 'text-sat-red border-sat-red/30 bg-sat-red/10',
};

function deriveStatus(lastCaptureDate?: string): DerivedStatus {
  if (!lastCaptureDate) return 'standby';
  const days = (Date.now() - new Date(lastCaptureDate).getTime()) / 86_400_000;
  if (days <= 7) return 'active';
  if (days <= 30) return 'standby';
  return 'stale';
}

export default function SatelliteExplorer() {
  const layers = useSatelliteLayers();
  const images = useSatelliteImages({ limit: 100 });
  const [searchParams] = useSearchParams();
  const highlightedLayerId = searchParams.get('layer');

  useEffect(() => {
    if (!highlightedLayerId) return;
    const el = document.getElementById(`satellite-layer-${highlightedLayerId}`);
    el?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }, [highlightedLayerId, layers.data]);

  const isLoading = layers.isLoading || images.isLoading;
  const isError = layers.isError || images.isError;

  const enrichedLayers = useMemo(() => {
    return (layers.data ?? []).map((l) => {
      const matches = (images.data ?? []).filter(
        (img) => img.layer_type.toLowerCase() === l.layer_id.toLowerCase() || img.layer_type.toLowerCase() === l.layer_name.toLowerCase()
      );
      const latest = matches.sort((a, b) => (a.capture_date < b.capture_date ? 1 : -1))[0];
      return {
        ...l,
        latestCapture: latest,
        status: deriveStatus(latest?.capture_date),
        recentImageCount: matches.length,
      };
    });
  }, [layers.data, images.data]);

  const statusCounts = (['active', 'standby', 'stale'] as DerivedStatus[]).map((st) => ({
    status: st,
    count: enrichedLayers.filter((l) => l.status === st).length,
  }));

  if (isError) {
    return (
      <AppLayout title="Satellite Explorer">
        <ErrorState onRetry={() => { layers.refetch(); images.refetch(); }} message="Could not reach the satellite imagery API." />
      </AppLayout>
    );
  }

  return (
    <AppLayout title="Satellite Explorer">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[1fr_360px]">
        {isLoading ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <ChartSkeleton height={180} />
            <ChartSkeleton height={180} />
          </div>
        ) : enrichedLayers.length === 0 ? (
          <GlassCard>
            <p className="text-sm text-ink-faint">No satellite layers configured on the backend yet.</p>
          </GlassCard>
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            {enrichedLayers.map((s, i) => (
              <GlassCard
                key={s.layer_id}
                delay={i * 0.05}
                className={cn(s.layer_id === highlightedLayerId && 'ring-2 ring-signal/60')}
              >
                <div id={`satellite-layer-${s.layer_id}`} className="flex items-start justify-between">
                  <div className="flex items-center gap-3">
                    <div className="relative flex h-11 w-11 items-center justify-center rounded-lg border border-telemetry/30 bg-telemetry/10 text-telemetry">
                      <SatIcon size={18} />
                      {s.status === 'active' && <span className="absolute -right-1 -top-1 h-2.5 w-2.5 animate-pulseRing rounded-full bg-sat-green" />}
                    </div>
                    <div>
                      <p className="font-display text-sm font-semibold text-ink-primary">{s.layer_name}</p>
                      <p className="font-mono text-[11px] text-ink-faint">{s.provider}</p>
                    </div>
                  </div>
                  <span className={cn('rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider', statusStyle[s.status])}>
                    {s.status}
                  </span>
                </div>
                <p className="mt-3 text-xs text-ink-muted">{s.description}</p>
                <div className="mt-4 grid grid-cols-3 gap-2 border-t border-glass-border pt-3 font-mono text-[11px]">
                  <div><p className="text-ink-faint">Opacity</p><p className="text-ink-primary">{Math.round(s.default_opacity * 100)}%</p></div>
                  <div><p className="text-ink-faint">Resolution</p><p className="text-ink-primary">{s.latestCapture?.resolution_m ? `${s.latestCapture.resolution_m}m` : '—'}</p></div>
                  <div><p className="text-ink-faint">Last Capture</p><p className="text-ink-primary">{s.latestCapture ? new Date(s.latestCapture.capture_date).toLocaleDateString('en-IN') : '—'}</p></div>
                </div>
              </GlassCard>
            ))}
          </div>
        )}

        <div className="flex flex-col gap-4">
          <GlassCard hud={false} className="relative h-64 overflow-hidden">
            <p className="label-eyebrow">Ground Track — Schematic</p>
            <div className="relative mt-3 h-44 overflow-hidden rounded-lg bg-void-600">
              <div className="absolute inset-0 bg-grid-radar bg-grid opacity-40" />
              <div className="absolute inset-0 animate-scan bg-gradient-to-b from-transparent via-telemetry/20 to-transparent" />
              <motion.div
                className="absolute h-2 w-2 rounded-full bg-signal shadow-glow"
                animate={{ left: ['10%', '85%'], top: ['30%', '60%'] }}
                transition={{ duration: 6, repeat: Infinity, repeatType: 'reverse', ease: 'linear' }}
              />
              <div className="absolute left-1/2 top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border border-signal/60" />
            </div>
          </GlassCard>

          <GlassCard>
            <p className="label-eyebrow flex items-center gap-1.5"><Radio size={12} /> Imagery Coverage</p>
            <div className="mt-4 space-y-3">
              {statusCounts.map(({ status, count }) => (
                <div key={status}>
                  <div className="mb-1 flex justify-between text-xs">
                    <span className="capitalize text-ink-muted">{status}</span>
                    <span className="font-mono text-ink-primary">{count}/{enrichedLayers.length || 1}</span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/5">
                    <div
                      className={cn('h-full rounded-full', status === 'active' ? 'bg-sat-green' : status === 'standby' ? 'bg-sat-amber' : 'bg-sat-red')}
                      style={{ width: `${enrichedLayers.length ? (count / enrichedLayers.length) * 100 : 0}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </GlassCard>
        </div>
      </div>
    </AppLayout>
  );
}
