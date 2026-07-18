import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ArrowRight, Satellite, Globe2, Radio, ShieldAlert, Thermometer } from 'lucide-react';
import IndiaEarth from '../components/three/IndiaEarth';
import { useDashboardOverview, useDashboardMetrics } from '../hooks/useDashboard';
import GlassCard from '../components/ui/GlassCard';
import Button from '../components/ui/Button';

const pillars = [
  { icon: Thermometer, title: 'Climate Monitor', desc: 'District-level temperature, rainfall and AQI anomalies streamed from IMD ground stations and INSAT.' },
  { icon: ShieldAlert, title: 'Disaster Prediction', desc: 'ML models trained on two decades of cyclone, flood and heatwave signatures forecast risk before landfall.' },
  { icon: Satellite, title: 'Satellite Explorer', desc: 'Track CARTOSAT, RISAT and OCEANSAT constellations with live pass schedules and imagery coverage.' },
  { icon: Globe2, title: 'Simulation Lab', desc: 'Run SSP emissions scenarios forward to 2100 and visualize sea-level and temperature pathways.' },
];

const missionLog = [
  { year: '2019', text: 'BHUVAN geoportal integrates first national AQI mesh network.' },
  { year: '2022', text: 'Flood-risk LSTM deployed across 12 major river basins.' },
  { year: '2024', text: 'Digital twin architecture unifies 9 satellite payloads into one pipeline.' },
  { year: '2026', text: 'BHUVAN-Infinity launches real-time climate intelligence for all 766 districts.' },
];

export default function Landing() {
  // Real, live hero stats -- same /dashboard endpoints the actual app uses,
  // not a fabricated demo number. Falls back to an em dash (never a made-up
  // placeholder value) while loading or if the backend isn't reachable yet.
  const overview = useDashboardOverview();
  const metrics = useDashboardMetrics();

  const floatingStats = [
    {
      id: 'districts',
      label: 'Districts Monitored',
      value: overview.data ? String(overview.data.total_districts_monitored) : '—',
    },
    {
      id: 'alerts',
      label: 'Active Alerts',
      value: overview.data ? String(overview.data.active_alerts_count) : '—',
    },
    {
      id: 'metric',
      label: metrics.data?.metrics?.[0]?.label ?? 'National AQI',
      value: metrics.data?.metrics?.[0] ? String(metrics.data.metrics[0].value) : '—',
      unit: metrics.data?.metrics?.[0]?.unit,
    },
  ];
  return (
    <div className="relative overflow-x-hidden">
      {/* ---------- NAV ---------- */}
      <nav className="relative z-20 mx-auto flex max-w-7xl items-center justify-between px-6 py-6">
        <div className="flex items-center gap-2.5">
          <div className="relative flex h-8 w-8 items-center justify-center">
            <div className="absolute h-8 w-8 rounded-full border border-telemetry/40" />
            <div className="h-2.5 w-2.5 rounded-full bg-signal shadow-glow" />
          </div>
          <span className="font-display text-lg font-semibold tracking-wide">BHUVAN<span className="text-signal">-∞</span></span>
        </div>
        <div className="hidden items-center gap-8 font-mono text-xs uppercase tracking-wider text-ink-muted md:flex">
          <a href="#pillars" className="hover:text-ink-primary">Systems</a>
          <a href="#mission" className="hover:text-ink-primary">Mission Log</a>
          <a href="#footer" className="hover:text-ink-primary">Contact</a>
        </div>
        <Link to="/dashboard">
          <Button variant="secondary" size="sm">Launch Console</Button>
        </Link>
      </nav>

      {/* ---------- HERO ---------- */}
      <section className="relative mx-auto grid max-w-7xl grid-cols-1 items-center gap-8 px-6 pb-16 pt-8 lg:grid-cols-2 lg:pt-16">
        <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, ease: [0.16, 1, 0.3, 1] }}>
          <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-telemetry/30 bg-telemetry/5 px-3 py-1.5">
            <Radio size={12} className="text-telemetry animate-pulse" />
            <span className="label-eyebrow">Live Climate Data · NASA POWER + OpenAQ</span>
          </div>
          <h1 className="font-display text-4xl font-semibold leading-[1.08] tracking-tight sm:text-5xl lg:text-6xl">
            India's climate,
            <br />
            <span className="text-gradient-signal">rendered in real time.</span>
          </h1>
          <p className="mt-6 max-w-lg text-base leading-relaxed text-ink-muted sm:text-lg">
            BHUVAN-Infinity fuses ISRO satellite feeds, IMD ground sensors, and predictive AI into a single
            living model of India — from monsoon drift to district-level disaster risk, refreshed every few minutes.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-4">
            <Link to="/dashboard">
              <Button size="lg" icon={<ArrowRight size={18} />}>Enter Command Deck</Button>
            </Link>
            <Link to="/satellite-explorer">
              <Button variant="secondary" size="lg" icon={<Satellite size={18} />}>Track Satellites</Button>
            </Link>
          </div>
          <div className="mt-10 flex items-center gap-6 font-mono text-[11px] uppercase tracking-wider text-ink-faint">
            <span>766 Districts</span>
            <span className="h-1 w-1 rounded-full bg-ink-faint" />
            <span>9 Payloads</span>
            <span className="h-1 w-1 rounded-full bg-ink-faint" />
            <span>24/7 Coverage</span>
          </div>
        </motion.div>

        {/* Globe + floating stat cards */}
        <div className="relative h-[420px] sm:h-[520px] lg:h-[600px]">
          <div className="absolute inset-0 hud-corners group [&:hover]:opacity-100">
            <IndiaEarth />
          </div>

          {floatingStats.map((s, i) => (
            <motion.div
              key={s.id}
              initial={{ opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: 0.6 + i * 0.15, duration: 0.6 }}
              className={[
                'absolute animate-drift glass-panel hud-corners w-40 rounded-lg p-3',
                i === 0 && 'left-0 top-6 sm:top-10',
                i === 1 && 'right-0 top-1/2 -translate-y-1/2',
                i === 2 && 'bottom-4 left-6 sm:left-10',
              ].filter(Boolean).join(' ')}
              style={{ animationDelay: `${i * 0.7}s` }}
            >
              <p className="label-eyebrow truncate">{s.label}</p>
              <p className="mt-1 font-display text-xl font-semibold">
                {s.value}
                {s.unit && <span className="ml-1 text-xs text-ink-muted">{s.unit}</span>}
              </p>
            </motion.div>
          ))}
        </div>
      </section>

      {/* marquee */}
      <div className="relative border-y border-glass-border bg-white/[0.02] py-3">
        <div className="flex animate-marquee whitespace-nowrap font-mono text-xs text-ink-faint">
          {Array.from({ length: 2 }).map((_, r) => (
            <div key={r} className="flex shrink-0 gap-10 pr-10">
              {['CARTOSAT-3 · MAINTENANCE', 'RISAT-2BR1 · NOMINAL', 'INSAT-3DR · NOMINAL', 'OCEANSAT-3 · NOMINAL', 'CYCLONE BOB-04 · TRACKING', 'AQI DELHI · 312 CRITICAL'].map((t) => (
                <span key={t} className="flex items-center gap-2">
                  <span className="h-1.5 w-1.5 rounded-full bg-sat-green" /> {t}
                </span>
              ))}
            </div>
          ))}
        </div>
      </div>

      {/* ---------- PILLARS ---------- */}
      <section id="pillars" className="mx-auto max-w-7xl px-6 py-24">
        <div className="mb-12 max-w-xl">
          <p className="label-eyebrow">Systems Onboard</p>
          <h2 className="mt-2 font-display text-3xl font-semibold sm:text-4xl">Four instruments, one twin.</h2>
        </div>
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {pillars.map((p, i) => (
            <GlassCard key={p.title} delay={i * 0.1} className="flex flex-col gap-4">
              <div className="flex h-11 w-11 items-center justify-center rounded-lg border border-telemetry/30 bg-telemetry/10 text-telemetry">
                <p.icon size={20} />
              </div>
              <div>
                <p className="font-display text-base font-semibold text-ink-primary">{p.title}</p>
                <p className="mt-1.5 text-sm leading-relaxed text-ink-muted">{p.desc}</p>
              </div>
            </GlassCard>
          ))}
        </div>
      </section>

      {/* ---------- MISSION LOG (real sequence, so numbering is earned) ---------- */}
      <section id="mission" className="mx-auto max-w-7xl px-6 py-24">
        <div className="mb-12 max-w-xl">
          <p className="label-eyebrow">Mission Log</p>
          <h2 className="mt-2 font-display text-3xl font-semibold sm:text-4xl">How the twin came online.</h2>
        </div>
        <div className="relative border-l border-glass-border pl-8">
          {missionLog.map((m, i) => (
            <motion.div
              key={m.year}
              initial={{ opacity: 0, x: -16 }}
              whileInView={{ opacity: 1, x: 0 }}
              viewport={{ once: true }}
              transition={{ delay: i * 0.1 }}
              className="relative mb-10 last:mb-0"
            >
              <span className="absolute -left-[41px] top-1 h-3 w-3 rounded-full border-2 border-signal bg-void" />
              <p className="font-mono text-sm text-signal">{m.year}</p>
              <p className="mt-1 max-w-xl text-ink-muted">{m.text}</p>
            </motion.div>
          ))}
        </div>
      </section>

      {/* ---------- CTA ---------- */}
      <section className="mx-auto max-w-7xl px-6 py-24">
        <GlassCard className="flex flex-col items-center gap-6 py-16 text-center">
          <h2 className="max-w-xl font-display text-3xl font-semibold sm:text-4xl">
            Step onto the command deck.
          </h2>
          <p className="max-w-md text-ink-muted">Live dashboards, predictive alerts, and satellite tracking — no setup required.</p>
          <Link to="/dashboard">
            <Button size="lg" icon={<ArrowRight size={18} />}>Enter Command Deck</Button>
          </Link>
        </GlassCard>
      </section>

      {/* ---------- FOOTER ---------- */}
      <footer id="footer" className="border-t border-glass-border">
        <div className="mx-auto max-w-7xl px-6 py-12">
          <div className="grid grid-cols-2 gap-8 sm:grid-cols-4">
            <div className="col-span-2 sm:col-span-1">
              <div className="flex items-center gap-2">
                <div className="h-2 w-2 rounded-full bg-signal" />
                <span className="font-display text-sm font-semibold">BHUVAN-∞</span>
              </div>
              <p className="mt-2 text-xs text-ink-faint">AI-Powered Climate Intelligence Digital Twin for India. Frontend demo build — not affiliated with ISRO.</p>
            </div>
            {[
              { title: 'Platform', links: ['Dashboard', 'Climate Monitor', 'Disaster Prediction', 'Satellite Explorer'] },
              { title: 'Resources', links: ['Simulation Lab', 'AI Assistant', 'Reports', 'API Docs'] },
              { title: 'Organization', links: ['About', 'Settings', 'Status', 'Contact'] },
            ].map((col) => (
              <div key={col.title}>
                <p className="label-eyebrow">{col.title}</p>
                <ul className="mt-3 space-y-2 text-sm text-ink-muted">
                  {col.links.map((l) => (
                    <li key={l} className="hover:text-ink-primary cursor-pointer transition-colors">{l}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
          <div className="mt-10 flex flex-col items-center justify-between gap-4 border-t border-glass-border pt-6 sm:flex-row">
            <p className="text-xs text-ink-faint">© 2026 BHUVAN-Infinity. Built for demonstration purposes.</p>
            <a href="#" className="text-ink-faint hover:text-ink-primary"><Radio size={16} /></a>
          </div>
        </div>
      </footer>
    </div>
  );
}
