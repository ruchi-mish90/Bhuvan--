import { useState } from 'react';
import { motion } from 'framer-motion';
import { DistrictReading } from '../../types';
import { cn } from '../../lib/utils';

function riskColor(risk: number) {
  if (risk >= 80) return 'bg-sat-red/80 border-sat-red';
  if (risk >= 60) return 'bg-signal/70 border-signal';
  if (risk >= 40) return 'bg-sat-amber/60 border-sat-amber';
  return 'bg-sat-green/50 border-sat-green';
}

export default function DistrictHeatmap({ data }: { data: DistrictReading[] }) {
  const [active, setActive] = useState<DistrictReading | null>(null);

  return (
    <div className="relative">
      <div className="grid grid-cols-4 gap-2 sm:grid-cols-6 lg:grid-cols-9">
        {data.map((d, i) => (
          <motion.button
            key={d.id}
            initial={{ opacity: 0, scale: 0.8 }}
            whileInView={{ opacity: 1, scale: 1 }}
            viewport={{ once: true }}
            transition={{ delay: i * 0.02 }}
            onMouseEnter={() => setActive(d)}
            onMouseLeave={() => setActive(null)}
            className={cn(
              'aspect-square rounded-md border transition-transform hover:scale-110 hover:z-10 relative',
              riskColor(d.riskIndex)
            )}
            style={{ opacity: 0.35 + d.riskIndex / 150 }}
          />
        ))}
      </div>
      {active && (
        <div className="pointer-events-none absolute -top-2 left-1/2 z-20 w-56 -translate-x-1/2 -translate-y-full rounded-lg border border-glass-borderStrong bg-void-700 p-3 shadow-panel">
          <p className="text-sm font-semibold text-ink-primary">{active.district}</p>
          <p className="text-xs text-ink-muted">{active.state}</p>
          <div className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1 font-mono text-[11px] text-ink-muted">
            <span>Risk: <span className="text-ink-primary">{active.riskIndex}</span></span>
            <span>AQI: <span className="text-ink-primary">{active.aqi !== null ? Math.round(active.aqi) : 'N/A'}</span></span>
            <span>Temp: <span className="text-ink-primary">+{active.tempAnomaly}°C</span></span>
            <span>Rain: <span className="text-ink-primary">{active.rainfallDeviation}%</span></span>
          </div>
        </div>
      )}
      <div className="mt-4 flex items-center gap-4 font-mono text-[10px] uppercase tracking-wider text-ink-faint">
        <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-sm bg-sat-green/60" />Low</span>
        <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-sm bg-sat-amber/60" />Moderate</span>
        <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-sm bg-signal/70" />High</span>
        <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-sm bg-sat-red/80" />Critical</span>
      </div>
    </div>
  );
}
