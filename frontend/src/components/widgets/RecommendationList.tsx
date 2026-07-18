import { cn } from '../../lib/utils';
import { Recommendation, RecommendationCategory, RecommendationPriority } from '../../types/api';
import {
  ShieldAlert,
  Users,
  Wrench,
  Megaphone,
  Radar,
  HandCoins,
  LucideIcon,
} from 'lucide-react';

const PRIORITY_STYLE: Record<RecommendationPriority, { badge: string; dot: string; border: string }> = {
  critical: { badge: 'text-sat-red bg-sat-red/10 border-sat-red/30', dot: 'bg-sat-red', border: 'border-l-sat-red' },
  high: { badge: 'text-signal bg-signal/10 border-signal/30', dot: 'bg-signal', border: 'border-l-signal' },
  medium: { badge: 'text-sat-amber bg-sat-amber/10 border-sat-amber/30', dot: 'bg-sat-amber', border: 'border-l-sat-amber' },
  low: { badge: 'text-sat-green bg-sat-green/10 border-sat-green/30', dot: 'bg-sat-green', border: 'border-l-sat-green' },
};

const CATEGORY_ICON: Record<RecommendationCategory, LucideIcon> = {
  evacuation: Users,
  resource_deployment: Wrench,
  infrastructure: ShieldAlert,
  public_safety: Megaphone,
  monitoring: Radar,
  economic_relief: HandCoins,
};

const CATEGORY_LABEL: Record<RecommendationCategory, string> = {
  evacuation: 'Evacuation',
  resource_deployment: 'Resource Deployment',
  infrastructure: 'Infrastructure',
  public_safety: 'Public Safety',
  monitoring: 'Monitoring',
  economic_relief: 'Economic Relief',
};

/**
 * One card per action from the backend's rule-based recommendation engine
 * (app/services/recommendation_engine.py). The `reason` line is rendered
 * verbatim from the backend -- it always cites the actual risk score,
 * population count, infrastructure risk, or dollar figure that triggered
 * THIS specific action for THIS specific prediction, so no two districts
 * with different underlying numbers ever show the identical justification
 * even if they happen to share an action.
 */
function RecommendationCard({ rec }: { rec: Recommendation }) {
  const style = PRIORITY_STYLE[rec.priority] ?? PRIORITY_STYLE.medium;
  const Icon = CATEGORY_ICON[rec.category] ?? ShieldAlert;

  return (
    <div className={cn('rounded-lg border border-glass-border border-l-2 bg-white/[0.02] p-3', style.border)}>
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-start gap-2">
          <Icon size={14} className="mt-0.5 shrink-0 text-ink-muted" />
          <p className="text-sm font-medium leading-snug text-ink-primary">{rec.action}</p>
        </div>
        <span className={cn('shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-mono uppercase tracking-wide', style.badge)}>
          {rec.priority}
        </span>
      </div>
      <p className="mt-1.5 pl-[22px] text-[11px] leading-relaxed text-ink-faint">{rec.reason}</p>
      <p className="mt-1 pl-[22px] text-[10px] uppercase tracking-wider text-ink-faint/70">{CATEGORY_LABEL[rec.category] ?? rec.category}</p>
    </div>
  );
}

/**
 * Renders the full set of recommendations for one prediction, sorted by
 * priority (critical first) -- the same order the backend already returns
 * them in. Nothing here decides WHICH actions to show; that's entirely the
 * backend recommendation engine's job, evaluated against this prediction's
 * actual disaster type, risk level, population exposure, infrastructure
 * risk, and economic impact.
 */
export default function RecommendationList({
  recommendations,
  title = 'Recommendations',
}: {
  recommendations?: Recommendation[];
  title?: string;
}) {
  if (!recommendations || recommendations.length === 0) return null;

  return (
    <div>
      <p className="label-eyebrow mb-2 flex items-center gap-1.5">
        <ShieldAlert size={12} /> {title}
      </p>
      <div className="space-y-2">
        {recommendations.map((rec) => (
          <RecommendationCard key={rec.id} rec={rec} />
        ))}
      </div>
    </div>
  );
}
