import { AnimatePresence, motion } from 'framer-motion';
import { X, Bell, CloudOff, LogIn } from 'lucide-react';
import { useNotifications } from '../../hooks/useNotifications';
import { cn } from '../../lib/utils';

const typeDot: Record<string, string> = {
  alert: 'bg-sat-red',
  simulation: 'bg-telemetry',
  report: 'bg-sat-green',
  system: 'bg-sat-amber',
};

function timeAgo(iso: string): string {
  const diffMs = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diffMs / 60_000);
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins} min ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs} hr ago`;
  return `${Math.floor(hrs / 24)} d ago`;
}

export default function NotificationPanel({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { data: notifications, isLoading, isError, error } = useNotifications();
  const isAuthError = isError && /401|unauthorized|not authenticated/i.test(error?.message ?? '');

  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm"
          />
          <motion.div
            initial={{ x: '100%' }}
            animate={{ x: 0 }}
            exit={{ x: '100%' }}
            transition={{ type: 'spring', damping: 28, stiffness: 260 }}
            className="fixed right-0 top-0 z-50 h-screen w-full max-w-sm border-l border-glass-border bg-void-800/95 backdrop-blur-xl"
          >
            <div className="flex h-16 items-center justify-between border-b border-glass-border px-5">
              <div className="flex items-center gap-2">
                <Bell size={16} className="text-telemetry" />
                <p className="font-display text-sm font-semibold">Notifications</p>
              </div>
              <button onClick={onClose} className="text-ink-faint hover:text-ink-primary">
                <X size={18} />
              </button>
            </div>
            <div className="flex flex-col divide-y divide-glass-border overflow-y-auto" style={{ height: 'calc(100vh - 64px)' }}>
              {isLoading && (
                <div className="flex flex-col gap-3 px-5 py-4">
                  {[0, 1, 2].map((i) => (
                    <div key={i} className="h-14 animate-pulse rounded-lg bg-white/5" />
                  ))}
                </div>
              )}

              {isAuthError && (
                <div className="flex flex-col items-center gap-2 px-5 py-10 text-center">
                  <LogIn size={20} className="text-ink-faint" />
                  <p className="text-sm text-ink-muted">Sign in to see your notifications.</p>
                </div>
              )}

              {!isLoading && !isAuthError && isError && (
                <div className="flex flex-col items-center gap-2 px-5 py-10 text-center">
                  <CloudOff size={20} className="text-ink-faint" />
                  <p className="text-sm text-ink-muted">Couldn't reach the backend.</p>
                  <p className="text-xs text-ink-faint">{error?.message}</p>
                </div>
              )}

              {!isLoading && !isError && notifications.length === 0 && (
                <div className="flex flex-col items-center gap-2 px-5 py-10 text-center">
                  <Bell size={20} className="text-ink-faint" />
                  <p className="text-sm text-ink-muted">No notifications yet.</p>
                  <p className="text-xs text-ink-faint">New alerts and updates will show up here in real time.</p>
                </div>
              )}

              {!isLoading &&
                notifications.map((n) => (
                  <div key={n.id} className={cn('flex gap-3 px-5 py-4 hover:bg-white/5', !n.is_read && 'bg-white/[0.02]')}>
                    <span className={cn('mt-1.5 h-2 w-2 shrink-0 rounded-full', typeDot[n.type] ?? 'bg-ink-faint')} />
                    <div>
                      <p className="text-sm font-medium text-ink-primary">{n.title}</p>
                      <p className="mt-0.5 text-xs text-ink-muted">{n.message}</p>
                      <p className="mt-1.5 font-mono text-[10px] uppercase tracking-wider text-ink-faint">
                        {timeAgo(n.created_at)}
                      </p>
                    </div>
                  </div>
                ))}
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
