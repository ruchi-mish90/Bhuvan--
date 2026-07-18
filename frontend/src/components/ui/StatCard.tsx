import * as Icons from 'lucide-react';
import { StatMetric } from '../../types';
import GlassCard from './GlassCard';
import AnimatedNumber from './AnimatedNumber';
import { severityColor, cn } from '../../lib/utils';
import { ResponsiveContainer, AreaChart, Area } from 'recharts';

export default function StatCard({ stat, delay = 0 }: { stat: StatMetric; delay?: number }) {
  const Icon = (Icons as any)[stat.icon || 'Activity'] || Icons.Activity;
  const positive = (stat.delta ?? 0) >= 0;
  const chartData = (stat.sparkline || []).map((v, i) => ({ i, v }));

  return (
    <GlassCard delay={delay} className="flex flex-col gap-3 overflow-hidden">
      <div className="flex items-start justify-between">
        <div className={cn('flex h-9 w-9 items-center justify-center rounded-lg border', severityColor[stat.severity || 'nominal'])}>
          <Icon size={16} strokeWidth={2} />
        </div>
        {stat.delta !== undefined && (
          <span className={cn('font-mono text-xs', positive ? 'text-sat-red' : 'text-sat-green')}>
            {positive ? '▲' : '▼'} {Math.abs(stat.delta)}%
          </span>
        )}
      </div>
      <div>
        <p className="label-eyebrow">{stat.label}</p>
        <p className="mt-1 font-display text-2xl font-semibold text-ink-primary">
          <AnimatedNumber value={stat.value} />
          {stat.unit && <span className="ml-1 text-sm text-ink-muted">{stat.unit}</span>}
        </p>
      </div>
      {chartData.length > 0 && (
        <div className="h-10 w-full opacity-80">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData}>
              <defs>
                <linearGradient id={`spark-${stat.id}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#00D9FF" stopOpacity={0.4} />
                  <stop offset="100%" stopColor="#00D9FF" stopOpacity={0} />
                </linearGradient>
              </defs>
              <Area type="monotone" dataKey="v" stroke="#00D9FF" strokeWidth={1.5} fill={`url(#spark-${stat.id})`} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
      {stat.deltaLabel && <p className="text-[11px] text-ink-faint">{stat.deltaLabel}</p>}
    </GlassCard>
  );
}
