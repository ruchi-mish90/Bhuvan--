import { useState } from 'react';
import AppLayout from '../components/layout/AppLayout';
import GlassCard from '../components/ui/GlassCard';
import { cn } from '../lib/utils';
import { useAuthUser } from '../hooks/useAuthUser';
import { User, Bell, Shield, Palette, Database, Info } from 'lucide-react';

function Toggle({ enabled, onChange }: { enabled: boolean; onChange: () => void }) {
  return (
    <button
      onClick={onChange}
      className={cn('relative h-6 w-11 rounded-full transition-colors', enabled ? 'bg-signal' : 'bg-white/10')}
    >
      <span className={cn('absolute top-0.5 h-5 w-5 rounded-full bg-white transition-transform', enabled ? 'translate-x-5' : 'translate-x-0.5')} />
    </button>
  );
}

const sections = [
  { id: 'profile', label: 'Profile', icon: User },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'appearance', label: 'Appearance', icon: Palette },
  { id: 'data', label: 'Data Sources', icon: Database },
  { id: 'security', label: 'Security', icon: Shield },
];

// Honest, real integration status -- matches exactly what's actually wired
// in the backend (app/integrations/*). River gauge telemetry is deliberately
// absent: this app has never ingested it, and claiming otherwise here would
// contradict the `missing_signals` the disaster risk API already reports.
const dataSources = [
  { name: 'NASA POWER (Climate Reanalysis)', status: 'connected', note: 'Real daily temperature, rainfall, humidity, wind, solar data' },
  { name: 'OpenAQ (Air Quality)', status: 'depends', note: 'Real when OPENAQ_API_KEY is configured; otherwise AQI stays unset' },
  { name: 'ISRO Bhuvan (Satellite Imagery)', status: 'mock', note: 'No public self-serve API key exists yet -- returns clearly-labeled mock scenes' },
];

const statusStyle: Record<string, string> = {
  connected: 'text-sat-green',
  depends: 'text-sat-amber',
  mock: 'text-ink-faint',
};
const statusDot: Record<string, string> = {
  connected: 'bg-sat-green',
  depends: 'bg-sat-amber',
  mock: 'bg-ink-faint',
};
const statusLabel: Record<string, string> = {
  connected: 'Connected',
  depends: 'Configuration-dependent',
  mock: 'Mock data (no live source available)',
};

export default function Settings() {
  const [active, setActive] = useState('profile');
  const [toggles, setToggles] = useState({ critical: true, weekly: true, satellite: false, email: true });
  const { user, loading, isSignedIn } = useAuthUser();

  return (
    <AppLayout title="Settings">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[240px_1fr]">
        <GlassCard hud={false} className="h-max">
          <div className="flex flex-col gap-1">
            {sections.map((s) => (
              <button
                key={s.id}
                onClick={() => setActive(s.id)}
                className={cn(
                  'flex items-center gap-2.5 rounded-lg px-3 py-2.5 text-left text-sm transition-colors',
                  active === s.id ? 'bg-signal/10 text-signal' : 'text-ink-muted hover:bg-white/5 hover:text-ink-primary'
                )}
              >
                <s.icon size={16} /> {s.label}
              </button>
            ))}
          </div>
        </GlassCard>

        <GlassCard hud={false}>
          {active === 'profile' && (
            <div className="space-y-5">
              <p className="font-display text-lg font-semibold">Profile</p>

              {loading && <p className="text-sm text-ink-faint">Loading session…</p>}

              {!loading && !isSignedIn && (
                <div className="flex items-start gap-2 rounded-lg border border-glass-border bg-white/[0.02] p-3 text-xs text-ink-muted">
                  <Info size={14} className="mt-0.5 shrink-0" />
                  <span>You're not signed in, so there's no profile to show. Sign in to see your real account details.</span>
                </div>
              )}

              {!loading && isSignedIn && (
                <>
                  <div className="flex items-center gap-4">
                    <div className="h-16 w-16 rounded-full border border-glass-borderStrong bg-gradient-to-br from-telemetry/30 to-signal/30" />
                    <div>
                      <p className="text-sm font-medium text-ink-primary">{user?.email}</p>
                      <p className="text-xs text-ink-faint">User ID: {user?.id}</p>
                    </div>
                  </div>
                  <div className="flex items-start gap-2 rounded-lg border border-glass-border bg-white/[0.02] p-3 text-xs text-ink-muted">
                    <Info size={14} className="mt-0.5 shrink-0" />
                    <span>
                      Email is your real, signed-in account (from Supabase Auth). Extended profile fields (name,
                      organization, role) aren't wired to a backend endpoint yet, so they're intentionally left out
                      here rather than shown as fake/editable data.
                    </span>
                  </div>
                </>
              )}
            </div>
          )}

          {active === 'notifications' && (
            <div className="space-y-5">
              <p className="font-display text-lg font-semibold">Notifications</p>
              <div className="flex items-start gap-2 rounded-lg border border-glass-border bg-white/[0.02] p-3 text-xs text-ink-muted">
                <Info size={14} className="mt-0.5 shrink-0" />
                <span>These toggles are local to this browser session for now -- they aren't yet persisted to your account server-side.</span>
              </div>
              {[
                { key: 'critical', label: 'Critical alerts', desc: 'Cyclones, extreme heat, and severe flood warnings.' },
                { key: 'weekly', label: 'Weekly digest', desc: 'Summary of national climate indicators every Monday.' },
                { key: 'satellite', label: 'Satellite pass reminders', desc: 'Notify before scheduled overpasses.' },
                { key: 'email', label: 'Email notifications', desc: 'Mirror in-app alerts to your inbox.' },
              ].map((t) => (
                <div key={t.key} className="flex items-center justify-between border-b border-glass-border pb-4 last:border-0">
                  <div>
                    <p className="text-sm font-medium text-ink-primary">{t.label}</p>
                    <p className="text-xs text-ink-muted">{t.desc}</p>
                  </div>
                  <Toggle enabled={(toggles as any)[t.key]} onChange={() => setToggles((s) => ({ ...s, [t.key]: !(s as any)[t.key] }))} />
                </div>
              ))}
            </div>
          )}

          {active === 'appearance' && (
            <div className="space-y-5">
              <p className="font-display text-lg font-semibold">Appearance</p>
              <div>
                <p className="mb-2 text-xs text-ink-muted">Theme</p>
                <div className="flex gap-3">
                  <div className="flex h-16 w-24 items-center justify-center rounded-lg border-2 border-signal bg-void-700 text-[11px] text-ink-primary">Dark (Active)</div>
                  <div className="flex h-16 w-24 items-center justify-center rounded-lg border border-glass-border bg-white/90 text-[11px] text-void opacity-50">Light</div>
                </div>
              </div>
              <div>
                <p className="mb-2 text-xs text-ink-muted">Accent Color</p>
                <div className="flex gap-2">
                  {['#FF6B35', '#00D9FF', '#6EE7B7', '#FBBF24'].map((c) => (
                    <button key={c} className="h-8 w-8 rounded-full border-2 border-white/20" style={{ background: c }} />
                  ))}
                </div>
              </div>
            </div>
          )}

          {active === 'data' && (
            <div className="space-y-4">
              <p className="font-display text-lg font-semibold">Data Sources</p>
              <p className="text-xs text-ink-muted">
                Real integration status -- matches what this deployment actually ingests, not a demo checklist.
              </p>
              {dataSources.map((s) => (
                <div key={s.name} className="rounded-lg border border-glass-border px-4 py-3">
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-ink-primary">{s.name}</span>
                    <span className={cn('flex items-center gap-1.5 font-mono text-[11px]', statusStyle[s.status])}>
                      <span className={cn('h-1.5 w-1.5 rounded-full', statusDot[s.status])} /> {statusLabel[s.status]}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-ink-faint">{s.note}</p>
                </div>
              ))}
            </div>
          )}

          {active === 'security' && (
            <div className="space-y-5">
              <p className="font-display text-lg font-semibold">Security</p>
              <p className="text-xs text-ink-muted">
                Authentication is handled by Supabase Auth. Password changes and 2FA are managed in your Supabase
                account settings, not in this app directly yet.
              </p>
            </div>
          )}
        </GlassCard>
      </div>
    </AppLayout>
  );
}
