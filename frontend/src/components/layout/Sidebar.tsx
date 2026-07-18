import { NavLink } from 'react-router-dom';
import * as Icons from 'lucide-react';
import { motion } from 'framer-motion';
import { navItems } from '../../data/nav';
import { cn } from '../../lib/utils';
import { useDashboardOverview } from '../../hooks/useDashboard';

export default function Sidebar({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  // Real active-alert count, not a hardcoded badge -- drives the
  // Disaster Prediction nav badge from the same live /dashboard/overview
  // data the Dashboard page itself uses.
  const overview = useDashboardOverview();
  const liveBadges: Record<string, number | undefined> = {
    '/disaster-prediction': overview.data?.active_alerts_count,
  };

  return (
    <aside
      className={cn(
        'fixed left-0 top-0 z-40 hidden h-screen flex-col border-r border-glass-border bg-void-800/80 backdrop-blur-xl transition-all duration-300 lg:flex',
        collapsed ? 'w-[76px]' : 'w-64'
      )}
    >
      <div className="flex h-16 items-center gap-3 border-b border-glass-border px-5">
        <div className="relative flex h-8 w-8 shrink-0 items-center justify-center">
          <div className="absolute h-8 w-8 rounded-full border border-telemetry/40" />
          <div className="h-2.5 w-2.5 rounded-full bg-signal shadow-glow" />
        </div>
        {!collapsed && (
          <div className="overflow-hidden">
            <p className="font-display text-sm font-semibold leading-tight tracking-wide text-ink-primary">BHUVAN<span className="text-signal">-∞</span></p>
            <p className="font-mono text-[10px] uppercase tracking-[0.15em] text-ink-faint">Digital Twin · India</p>
          </div>
        )}
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {navItems.map((item) => {
          const Icon = (Icons as any)[item.icon] || Icons.Circle;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              className={({ isActive }) =>
                cn(
                  'group relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-colors',
                  isActive ? 'bg-signal/10 text-signal' : 'text-ink-muted hover:bg-white/5 hover:text-ink-primary'
                )
              }
            >
              {({ isActive }) => (
                <>
                  {isActive && (
                    <motion.span
                      layoutId="active-pill"
                      className="absolute left-0 top-1/2 h-5 w-[3px] -translate-y-1/2 rounded-full bg-signal shadow-glow"
                    />
                  )}
                  <Icon size={18} strokeWidth={1.8} className="shrink-0" />
                  {!collapsed && <span className="truncate font-medium">{item.label}</span>}
                  {!collapsed && !!liveBadges[item.path] && (
                    <span className="ml-auto rounded-full bg-sat-red/20 px-1.5 py-0.5 font-mono text-[10px] text-sat-red">
                      {liveBadges[item.path]}
                    </span>
                  )}
                </>
              )}
            </NavLink>
          );
        })}
      </nav>

      <div className="border-t border-glass-border p-3">
        <button
          onClick={onToggle}
          className="flex w-full items-center justify-center gap-2 rounded-lg py-2 text-ink-faint hover:bg-white/5 hover:text-ink-primary transition-colors"
        >
          <Icons.PanelLeftClose size={16} className={cn('transition-transform', collapsed && 'rotate-180')} />
        </button>
      </div>
    </aside>
  );
}
