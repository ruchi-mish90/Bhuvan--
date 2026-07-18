import { AlertOctagon, RefreshCw } from 'lucide-react';
import Button from './Button';

export default function ErrorState({
  title = 'Signal lost',
  message = 'We could not reach the telemetry feed for this module. The connection may be temporarily unavailable.',
  onRetry,
}: {
  title?: string;
  message?: string;
  onRetry?: () => void;
}) {
  return (
    <div className="glass-panel flex flex-col items-center justify-center gap-4 rounded-xl p-12 text-center">
      <div className="flex h-14 w-14 items-center justify-center rounded-full border border-sat-red/30 bg-sat-red/10 text-sat-red">
        <AlertOctagon size={26} />
      </div>
      <div>
        <p className="font-display text-lg font-semibold text-ink-primary">{title}</p>
        <p className="mt-1 max-w-sm text-sm text-ink-muted">{message}</p>
      </div>
      {onRetry && (
        <Button variant="secondary" size="sm" icon={<RefreshCw size={14} />} onClick={onRetry}>
          Retry connection
        </Button>
      )}
    </div>
  );
}
