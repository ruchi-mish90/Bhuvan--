import { Severity } from '../../types';
import { severityColor, severityDot, severityLabel, cn } from '../../lib/utils';

export default function Badge({ severity, className }: { severity: Severity; className?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-mono uppercase tracking-wider', severityColor[severity], className)}>
      <span className={cn('h-1.5 w-1.5 rounded-full', severityDot[severity])} />
      {severityLabel[severity]}
    </span>
  );
}
