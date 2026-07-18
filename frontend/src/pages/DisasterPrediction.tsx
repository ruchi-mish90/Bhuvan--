import { useMemo } from 'react';
import { motion } from 'framer-motion';
import AppLayout from '../components/layout/AppLayout';
import GlassCard from '../components/ui/GlassCard';
import Badge from '../components/ui/Badge';
import ErrorState from '../components/ui/ErrorState';
import { ChartSkeleton } from '../components/ui/Skeleton';
import { useAllDisasterOverviews } from '../hooks/useDisaster';
import { useDistricts } from '../hooks/useDistricts';
import { severityColor, cn } from '../lib/utils';
import { Severity } from '../types';
import { PredictionExplanation, Recommendation, RiskLevel } from '../types/api';
import { ExplanationPanel } from '../components/widgets/ExplanationCard';
import RecommendationList from '../components/widgets/RecommendationList';
import { CloudLightning, Sun, Waves, Droplet } from 'lucide-react';

const typeIcon: Record<string, any> = {
  cyclone: CloudLightning,
  flood: Waves,
  heatwave: Sun,
  drought: Droplet,
};

const riskLevelToSeverity: Record<RiskLevel, Severity> = {
  low: 'nominal',
  moderate: 'watch',
  high: 'warning',
  severe: 'critical',
};

interface FlatPrediction {
  id: string;
  type: string;
  region: string;
  state: string;
  probability: number;
  riskLevel: RiskLevel;
  severity: Severity;
  population?: number | null;
  explanation?: PredictionExplanation | null;
  recommendations?: Recommendation[];
}

export default function DisasterPrediction() {
  const disasters = useAllDisasterOverviews();
  const districts = useDistricts();

  const populationByDistrict = useMemo(() => {
    const map = new Map<string, number | null | undefined>();
    (districts.data ?? []).forEach((d) => map.set(d.id, d.population));
    return map;
  }, [districts.data]);

  const predictions: FlatPrediction[] = useMemo(() => {
    const rows: FlatPrediction[] = [];
    disasters.data.forEach(({ type, overview }) => {
      (overview?.districts ?? []).slice(0, 6).forEach((d) => {
        rows.push({
          id: `${type}-${d.district_id}`,
          type,
          region: d.district_name,
          state: d.state,
          probability: Math.round(d.probability_pct ?? d.risk_score),
          riskLevel: d.risk_level,
          severity: riskLevelToSeverity[d.risk_level],
          population: populationByDistrict.get(d.district_id),
          explanation: d.explanation,
          recommendations: d.recommendations,
        });
      });
    });
    return rows.sort((a, b) => b.probability - a.probability);
  }, [disasters.data, populationByDistrict]);

  const isLoading = disasters.isLoading || districts.isLoading;
  const isError = disasters.isError;

  const totalPopulationAtRisk = predictions.reduce((a, b) => a + (b.population ?? 0), 0);
  const avgProbability = predictions.length
    ? Math.round(predictions.reduce((a, b) => a + b.probability, 0) / predictions.length)
    : 0;
  const criticalCount = predictions.filter((p) => p.severity === 'critical').length;

  if (isError) {
    return (
      <AppLayout title="Disaster Prediction">
        <ErrorState onRetry={() => disasters.refetch()} message="Could not reach the disaster risk API." />
      </AppLayout>
    );
  }

  return (
    <AppLayout title="Disaster Prediction">
      <div className="mb-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
        {[
          { label: 'Active Predictions', value: predictions.length },
          { label: 'Critical', value: criticalCount },
          { label: 'Avg. Probability', value: `${avgProbability}%` },
          { label: 'Population in Listed Districts', value: (totalPopulationAtRisk / 1_000_000).toFixed(1) + 'M' },
        ].map((s, i) => (
          <GlassCard key={s.label} delay={i * 0.05} className="text-center sm:text-left">
            <p className="label-eyebrow">{s.label}</p>
            <p className="mt-1 font-display text-2xl font-semibold text-ink-primary">{s.value}</p>
          </GlassCard>
        ))}
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <ChartSkeleton height={220} />
          <ChartSkeleton height={220} />
        </div>
      ) : predictions.length === 0 ? (
        <GlassCard>
          <p className="text-sm text-ink-faint">No forecast data yet. Run the forecast generation task on the backend to populate this view.</p>
        </GlassCard>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {predictions.map((p, i) => {
            const Icon = typeIcon[p.type] ?? CloudLightning;
            return (
              <GlassCard key={p.id} delay={i * 0.03}>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <div className={cn('flex h-11 w-11 items-center justify-center rounded-lg border', severityColor[p.severity])}>
                      <Icon size={20} />
                    </div>
                    <div>
                      <p className="font-display text-base font-semibold capitalize text-ink-primary">{p.type} — {p.region}</p>
                      <p className="text-xs text-ink-muted">{p.state}</p>
                    </div>
                  </div>
                  <Badge severity={p.severity} />
                </div>

                <div className="mt-5">
                  <div className="mb-1.5 flex items-center justify-between text-xs">
                    <span className="text-ink-muted">Probability</span>
                    <span className="font-mono text-ink-primary">{p.probability}%</span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-white/5">
                    <motion.div
                      initial={{ width: 0 }}
                      whileInView={{ width: `${p.probability}%` }}
                      viewport={{ once: true }}
                      transition={{ duration: 0.8, ease: 'easeOut' }}
                      className={cn('h-full rounded-full', p.probability > 80 ? 'bg-sat-red' : p.probability > 60 ? 'bg-signal' : 'bg-sat-amber')}
                    />
                  </div>
                </div>

                <div className="mt-4 grid grid-cols-2 gap-3 border-t border-glass-border pt-4 text-xs">
                  <div>
                    <p className="text-ink-faint">Risk Level</p>
                    <p className="mt-0.5 font-mono capitalize text-ink-primary">{p.riskLevel}</p>
                  </div>
                  <div>
                    <p className="text-ink-faint">District Population</p>
                    <p className="mt-0.5 font-mono text-ink-primary">{p.population ? `${(p.population / 1000).toFixed(0)}K` : '—'}</p>
                  </div>
                </div>

                {p.recommendations && p.recommendations.length > 0 && (
                  <div className="mt-4 border-t border-glass-border pt-4">
                    <RecommendationList recommendations={p.recommendations} />
                  </div>
                )}

                {p.explanation && (
                  <div className="mt-4 border-t border-glass-border pt-4">
                    <ExplanationPanel explanation={p.explanation} />
                  </div>
                )}
              </GlassCard>
            );
          })}
        </div>
      )}
    </AppLayout>
  );
}
