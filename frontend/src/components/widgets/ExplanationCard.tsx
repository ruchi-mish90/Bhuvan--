import { motion } from 'framer-motion';
import { Check, X, Minus, ShieldCheck } from 'lucide-react';
import GlassCard from '../ui/GlassCard';
import { cn } from '../../lib/utils';
import { PredictionExplanation } from '../../types/api';

const CONFIDENCE_COLOR: Record<string, string> = {
  High: 'text-sat-green border-sat-green/30 bg-sat-green/10',
  Moderate: 'text-sat-amber border-sat-amber/30 bg-sat-amber/10',
  Low: 'text-sat-red border-sat-red/30 bg-sat-red/10',
};

const METHOD_LABEL: Record<string, string> = {
  exact_tree_ensemble_decomposition: 'Exact model decomposition — every % below is derived directly from the trained model for this exact input, not estimated.',
  heuristic_weighted_formula: 'Documented fallback formula — not enough pooled history yet to train a model, so this uses the same hand-written, weighted formula that produced the score.',
  insufficient_data: 'No historical data available yet for this district/metric — score defaults to a neutral baseline.',
};

function directionIcon(direction: string) {
  if (direction === 'increases_risk') return <Check size={13} className="text-sat-red" />;
  if (direction === 'decreases_risk') return <X size={13} className="text-sat-green" />;
  return <Minus size={13} className="text-ink-faint" />;
}

function directionSign(direction: string) {
  if (direction === 'increases_risk') return '+';
  if (direction === 'decreases_risk') return '-';
  return '±';
}

function directionBarColor(direction: string) {
  if (direction === 'increases_risk') return 'bg-sat-red';
  if (direction === 'decreases_risk') return 'bg-sat-green';
  return 'bg-ink-faint';
}

/** Inner content only — no GlassCard wrapper. Use this when embedding inside
 * an existing card (e.g. one GlassCard per district row). */
export function ExplanationPanel({
  explanation,
  title,
}: {
  explanation: PredictionExplanation;
  title?: string;
}) {
  const confidenceClass = CONFIDENCE_COLOR[explanation.confidence_level] ?? CONFIDENCE_COLOR.Moderate;

  return (
    <div>
      <div className="flex items-start justify-between gap-3">
        <div>
          {title && <p className="label-eyebrow">{title}</p>}
          <p className="mt-1 font-display text-3xl font-semibold text-ink-primary">
            {explanation.risk_score}
            <span className="text-sm text-ink-faint">/100</span>
          </p>
        </div>
        <span
          className={cn(
            'inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-mono uppercase tracking-wider',
            confidenceClass
          )}
        >
          <ShieldCheck size={12} />
          {explanation.confidence_level} · {explanation.confidence_pct}%
        </span>
      </div>

      {explanation.top_factors.length > 0 ? (
        <div className="mt-5">
          <p className="mb-3 text-xs font-medium uppercase tracking-wider text-ink-faint">Why?</p>
          <div className="space-y-3">
            {explanation.top_factors.map((f, i) => (
              <div key={f.factor}>
                <div className="mb-1 flex items-center justify-between gap-2 text-xs">
                  <span className="flex items-center gap-1.5 text-ink-primary">
                    {directionIcon(f.direction)}
                    {f.factor}
                  </span>
                  <span className="shrink-0 font-mono text-ink-muted">
                    {directionSign(f.direction)}
                    {f.contribution_pct.toFixed(0)}%
                  </span>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/5">
                  <motion.div
                    initial={{ width: 0 }}
                    whileInView={{ width: `${f.contribution_pct}%` }}
                    viewport={{ once: true }}
                    transition={{ duration: 0.6, delay: i * 0.05, ease: 'easeOut' }}
                    className={cn('h-full rounded-full', directionBarColor(f.direction))}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <p className="mt-4 text-xs text-ink-faint">Not enough data yet to break this score down into contributing factors.</p>
      )}

      {(explanation.training_years !== null && explanation.training_years !== undefined) && (
        <div className="mt-4 grid grid-cols-3 gap-2 rounded-lg border border-glass-border bg-white/[0.02] p-3">
          <div>
            <p className="text-[10px] text-ink-faint">Training Data</p>
            <p className="mt-0.5 font-mono text-xs text-ink-primary">{explanation.training_years}yr</p>
          </div>
          <div>
            <p className="text-[10px] text-ink-faint">Historical Events</p>
            <p className="mt-0.5 font-mono text-xs text-ink-primary">{explanation.historical_events ?? '—'}</p>
          </div>
          <div>
            <p className="text-[10px] text-ink-faint">Data Availability</p>
            <p className="mt-0.5 font-mono text-xs text-ink-primary">{explanation.data_availability_pct ?? '—'}%</p>
          </div>
        </div>
      )}

      <p className="mt-4 border-t border-glass-border pt-3 text-[11px] leading-relaxed text-ink-faint">
        {METHOD_LABEL[explanation.explanation_method] ?? explanation.explanation_method}
      </p>
    </div>
  );
}

/** Standalone card version (wraps ExplanationPanel in a GlassCard). */
export default function ExplanationCard({
  explanation,
  title,
  className,
  delay,
}: {
  explanation: PredictionExplanation;
  title?: string;
  className?: string;
  delay?: number;
}) {
  return (
    <GlassCard className={className} delay={delay}>
      <ExplanationPanel explanation={explanation} title={title} />
    </GlassCard>
  );
}
