import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import AppLayout from '../components/layout/AppLayout';
import GlassCard from '../components/ui/GlassCard';
import Button from '../components/ui/Button';
import ErrorState from '../components/ui/ErrorState';
import Badge from '../components/ui/Badge';
import ImpactMap from '../components/widgets/ImpactMap';
import ExplanationCard from '../components/widgets/ExplanationCard';
import RecommendationList from '../components/widgets/RecommendationList';
import ManualParametersPanel from '../components/widgets/ManualParametersPanel';
import { PredictionExplanation, Recommendation } from '../types/api';
import { useDistricts } from '../hooks/useDistricts';
import { useRunSimulation, useSimulationStatus } from '../hooks/useSimulation';
import { useSimulationOverlay } from '../hooks/useSimulationOverlay';
import { DisasterType } from '../types/api';
import { Severity } from '../types';
import { FlaskConical, Play, Loader2, ShieldAlert, Info, Download, Clock, Globe2 } from 'lucide-react';

const disasterTypes: DisasterType[] = ['flood', 'cyclone', 'drought', 'heatwave'];

const riskLevelToSeverity: Record<string, Severity> = {
  low: 'nominal',
  moderate: 'watch',
  high: 'warning',
  severe: 'critical',
};

function fmtUsd(n: number) {
  if (n >= 1_000_000) return `$${(n / 1_000_000).toFixed(2)}M`;
  if (n >= 1_000) return `$${(n / 1_000).toFixed(1)}K`;
  return `$${n}`;
}

function downloadFile(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function resultToCsv(result: Record<string, any>): string {
  const rows = [
    ['field', 'value'],
    ['district', `${result.district?.name}, ${result.district?.state}`],
    ['disaster_type', result.disaster_type],
    ['predicted_risk_index', result.predicted_risk_index],
    ['risk_level', result.risk_level],
    ['confidence_pct', result.confidence_pct],
    ['estimated_exposed_population', result.impact?.estimated_exposed_population],
    ['estimated_economic_loss_usd', result.impact?.estimated_economic_loss_usd],
    ['generated_at', result.generated_at],
    ['model_type', result.model_metadata?.model_type],
    ['training_samples', result.model_metadata?.n_samples],
    ['validation_mae', result.model_metadata?.mae],
    ['validation_r2', result.model_metadata?.r2],
  ];
  return rows.map((r) => r.map((v) => `"${String(v ?? '').replace(/"/g, '""')}"`).join(',')).join('\n');
}

export default function SimulationLab() {
  const [mode, setMode] = useState<'ml' | 'manual'>('ml');
  const districts = useDistricts();
  const [districtId, setDistrictId] = useState<string | undefined>(undefined);
  const [disasterType, setDisasterType] = useState<DisasterType>('flood');
  const [intensity, setIntensity] = useState(0.6);
  const [durationHours, setDurationHours] = useState(24);
  const [activeSimId, setActiveSimId] = useState<string | undefined>(undefined);

  useEffect(() => {
    if (!districtId && districts.data && districts.data.length > 0) {
      setDistrictId(districts.data[0].id);
    }
  }, [districts.data, districtId]);

  const runMutation = useRunSimulation();
  const status = useSimulationStatus(activeSimId);
  const { setOverlay } = useSimulationOverlay();

  const isRunning = status.data?.status === 'queued' || status.data?.status === 'running';
  const result = status.data?.status === 'completed' ? (status.data.result as Record<string, any> | null) : null;
  const selectedDistrict = (districts.data ?? []).find((d) => d.id === districtId);

  // Push every completed simulation onto the shared overlay so the Digital
  // Twin globe can render it -- this is the "simulation-on-twin" feedback
  // loop: what you configure here shows up as a real highlighted district
  // on the 3D map, not just a number on this page.
  useEffect(() => {
    if (result && selectedDistrict) {
      setOverlay({
        districtId: selectedDistrict.id,
        districtName: selectedDistrict.name,
        state: selectedDistrict.state,
        latitude: selectedDistrict.latitude,
        longitude: selectedDistrict.longitude,
        disasterType: result.disaster_type,
        riskLevel: result.risk_level,
        riskIndex: result.predicted_risk_index,
        confidencePct: result.confidence_pct,
        generatedAt: result.generated_at,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [result?.generated_at]);

  function handleRun() {
    if (!districtId) return;
    runMutation.mutate(
      {
        district_id: districtId,
        disaster_type: disasterType,
        parameters: { intensity, duration_hours: durationHours },
      },
      {
        onSuccess: (sim) => setActiveSimId(sim.id),
      }
    );
  }

  if (districts.isError) {
    return (
      <AppLayout title="Simulation Lab">
        <ErrorState onRetry={() => districts.refetch()} message="Could not reach the district API." />
      </AppLayout>
    );
  }

  const riskSeverity: Severity = result ? riskLevelToSeverity[result.risk_level] ?? 'nominal' : 'nominal';

  return (
    <AppLayout title="Simulation Lab">
      <div className="mb-4 inline-flex rounded-lg border border-glass-border bg-white/[0.02] p-1">
        <button
          onClick={() => setMode('ml')}
          className={`rounded-md px-3.5 py-1.5 text-xs font-medium transition-colors ${
            mode === 'ml' ? 'bg-telemetry/15 text-telemetry' : 'text-ink-muted hover:text-ink-primary'
          }`}
        >
          District Scenario (ML)
        </button>
        <button
          onClick={() => setMode('manual')}
          className={`rounded-md px-3.5 py-1.5 text-xs font-medium transition-colors ${
            mode === 'manual' ? 'bg-telemetry/15 text-telemetry' : 'text-ink-muted hover:text-ink-primary'
          }`}
        >
          Manual Parameters (Live)
        </button>
      </div>

      {mode === 'manual' && <ManualParametersPanel />}

      {mode === 'ml' && (
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[360px_1fr]">
        <GlassCard>
          <p className="label-eyebrow flex items-center gap-1.5"><FlaskConical size={12} /> Scenario Parameters</p>
          <div className="mt-4 space-y-5">
            <div>
              <p className="mb-2 text-xs text-ink-muted">District</p>
              <select
                value={districtId ?? ''}
                onChange={(e) => setDistrictId(e.target.value)}
                className="w-full rounded-lg border border-glass-border bg-void-600 px-3 py-2.5 text-sm text-ink-primary focus:outline-none focus:border-telemetry/40"
              >
                {(districts.data ?? []).map((d) => (
                  <option key={d.id} value={d.id}>{d.name}, {d.state}</option>
                ))}
              </select>
            </div>

            <div>
              <p className="mb-2 text-xs text-ink-muted">Disaster Type</p>
              <div className="grid grid-cols-2 gap-2">
                {disasterTypes.map((s) => (
                  <button
                    key={s}
                    onClick={() => setDisasterType(s)}
                    className={`rounded-lg border px-2 py-2 font-mono text-[11px] capitalize transition-colors ${
                      disasterType === s ? 'border-signal/50 bg-signal/10 text-signal' : 'border-glass-border text-ink-muted hover:text-ink-primary'
                    }`}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <div className="mb-2 flex justify-between text-xs text-ink-muted">
                <span>Intensity (scenario stress vs. data-driven baseline)</span>
                <span className="font-mono text-ink-primary">{intensity.toFixed(2)}</span>
              </div>
              <input type="range" min={0.1} max={1} step={0.05} value={intensity} onChange={(e) => setIntensity(Number(e.target.value))} className="w-full accent-signal" />
              <p className="mt-1 text-[10px] text-ink-faint">0.50 = model's own projection · higher = worse-case stress test · lower = milder what-if</p>
            </div>

            <div>
              <div className="mb-2 flex justify-between text-xs text-ink-muted">
                <span>Duration (hours)</span>
                <span className="font-mono text-ink-primary">{durationHours}h</span>
              </div>
              <input type="range" min={1} max={120} value={durationHours} onChange={(e) => setDurationHours(Number(e.target.value))} className="w-full accent-signal" />
            </div>

            <Button
              className="w-full"
              disabled={!districtId || isRunning}
              icon={isRunning ? <Loader2 size={15} className="animate-spin" /> : <Play size={15} />}
              onClick={handleRun}
            >
              {isRunning ? `Running model… ${status.data?.progress_pct ?? 0}%` : 'Run Simulation'}
            </Button>

            {runMutation.isError && (
              <p className="text-[11px] text-sat-red">Could not queue the simulation. Check that the backend is reachable.</p>
            )}
            <p className="text-[11px] leading-relaxed text-ink-faint">
              Trains/loads a real regression model on this app's ingested historical climate data, projects forward, and blends it with your scenario intensity. Typically a few seconds.
            </p>
          </div>
        </GlassCard>

        <div className="flex flex-col gap-4">
          <GlassCard>
            <div className="mb-4 flex items-start justify-between">
              <div>
                <p className="label-eyebrow">Predicted Risk Index</p>
                <p className="font-display text-sm text-ink-primary capitalize">{disasterType} scenario · {(districts.data ?? []).find((d) => d.id === districtId)?.name ?? '—'}</p>
              </div>
              {result && <Badge severity={riskSeverity} />}
            </div>

            {!activeSimId && (
              <p className="text-sm text-ink-faint">Configure parameters and run a simulation to see results here.</p>
            )}

            {activeSimId && isRunning && (
              <div className="flex flex-col items-center gap-3 py-10 text-ink-muted">
                <Loader2 size={24} className="animate-spin text-telemetry" />
                <p className="text-sm">Processing on the backend… {status.data?.progress_pct ?? 0}%</p>
              </div>
            )}

            {activeSimId && status.data?.status === 'failed' && (
              <p className="text-sm text-sat-red">{status.data.error_message ?? 'Simulation failed.'}</p>
            )}

            {result && (
              <>
                <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                  <div>
                    <p className="text-[11px] text-ink-faint">Predicted Risk Index</p>
                    <p className="font-display text-2xl font-semibold text-signal">{result.predicted_risk_index}<span className="text-sm text-ink-faint">/100</span></p>
                  </div>
                  <div>
                    <p className="text-[11px] text-ink-faint">Estimated Exposed Population</p>
                    <p className="font-display text-2xl font-semibold text-telemetry">{Number(result.impact?.estimated_exposed_population ?? 0).toLocaleString('en-IN')}</p>
                    <p className="text-[10px] text-ink-faint">
                      range {Number(result.impact?.exposed_population_range?.[0] ?? 0).toLocaleString('en-IN')}–{Number(result.impact?.exposed_population_range?.[1] ?? 0).toLocaleString('en-IN')}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] text-ink-faint">Estimated Economic Loss</p>
                    <p className="font-display text-2xl font-semibold text-ink-primary">{fmtUsd(result.impact?.estimated_economic_loss_usd ?? 0)}</p>
                    <p className="text-[10px] text-ink-faint">
                      range {fmtUsd(result.impact?.economic_loss_range_usd?.[0] ?? 0)}–{fmtUsd(result.impact?.economic_loss_range_usd?.[1] ?? 0)}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] text-ink-faint">Model Confidence</p>
                    <p className="font-display text-2xl font-semibold text-ink-primary">{result.confidence_pct}%</p>
                  </div>
                </div>

                <div className="mt-4 flex items-start gap-2 rounded-lg border border-glass-border bg-white/[0.02] p-3 text-xs text-ink-muted">
                  <Info size={14} className="mt-0.5 shrink-0 text-telemetry" />
                  <p>{result.confidence_explanation}</p>
                </div>

                {result.explanation && (
                  <ExplanationCard
                    className="mt-4"
                    title={`${String(result.disaster_type).charAt(0).toUpperCase()}${String(result.disaster_type).slice(1)} Risk`}
                    explanation={result.explanation as PredictionExplanation}
                  />
                )}

                <Link
                  to="/digital-twin"
                  className="mt-3 flex items-center justify-center gap-1.5 rounded-lg border border-signal/30 bg-signal/10 px-3 py-2 text-xs font-medium text-signal transition-colors hover:bg-signal/20"
                >
                  <Globe2 size={13} /> View this scenario on the Digital Twin globe
                </Link>

                <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[10px] text-ink-faint">
                  <span className="flex items-center gap-1"><Clock size={11} /> Generated {new Date(result.generated_at).toLocaleString('en-IN')}</span>
                  <div className="flex gap-2">
                    <button
                      onClick={() => downloadFile(`simulation-${result.district?.name}-${result.disaster_type}.json`, JSON.stringify(result, null, 2), 'application/json')}
                      className="flex items-center gap-1 rounded border border-glass-border px-2 py-1 hover:text-ink-primary"
                    >
                      <Download size={10} /> JSON
                    </button>
                    <button
                      onClick={() => downloadFile(`simulation-${result.district?.name}-${result.disaster_type}.csv`, resultToCsv(result), 'text/csv')}
                      className="flex items-center gap-1 rounded border border-glass-border px-2 py-1 hover:text-ink-primary"
                    >
                      <Download size={10} /> CSV
                    </button>
                  </div>
                </div>

                {result.data_sources?.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {result.data_sources.map((s: string, i: number) => (
                      <span key={i} className="rounded-full border border-glass-border px-2 py-0.5 font-mono text-[9px] text-ink-faint">{s}</span>
                    ))}
                  </div>
                )}
              </>
            )}
          </GlassCard>

          {result && (
            <>
              <GlassCard>
                <p className="label-eyebrow mb-3">Baseline vs. Your Scenario</p>
                <div className="grid grid-cols-2 gap-4">
                  {(['baseline', 'your_scenario'] as const).map((key) => {
                    const c = result.scenario_comparison?.[key];
                    if (!c) return null;
                    return (
                      <div key={key} className="rounded-lg border border-glass-border p-3">
                        <p className="text-[11px] uppercase tracking-wide text-ink-faint">{key === 'baseline' ? 'Model Baseline' : 'Your Scenario'}</p>
                        <p className="mt-1 font-display text-xl font-semibold text-ink-primary">{c.predicted_risk_index}<span className="text-xs text-ink-faint">/100</span></p>
                        <p className="text-xs capitalize text-ink-muted">{c.risk_level} risk</p>
                        <p className="mt-1 text-[11px] text-ink-faint">{Number(c.estimated_exposed_population).toLocaleString('en-IN')} exposed · {fmtUsd(c.estimated_economic_loss_usd)}</p>
                        <p className="mt-2 text-[10px] leading-relaxed text-ink-faint">{c.description}</p>
                      </div>
                    );
                  })}
                </div>
              </GlassCard>

              <GlassCard hud={false}>
                <p className="label-eyebrow mb-3">GIS Impact Zone</p>
                <ImpactMap gis={result.gis} />
                <div className="mt-3 flex flex-wrap gap-3 text-[10px] text-ink-faint">
                  <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-signal" /> Estimated radius (model estimate)</span>
                  {result.gis?.real_boundary_available && <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-full border border-telemetry" /> Real administrative boundary</span>}
                  <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-[#6EE7B7]" /> Hospitals ({result.gis?.infrastructure?.hospitals?.length ?? 0})</span>
                  <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-[#A78BFA]" /> Shelters ({result.gis?.infrastructure?.shelters?.length ?? 0})</span>
                </div>
                {result.gis?.secondary_exposure_districts?.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {result.gis.secondary_exposure_districts.map((d: any) => (
                      <span key={d.id} className="rounded-full border border-glass-border px-2 py-1 font-mono text-[10px] text-ink-muted">
                        {d.name} · {d.distance_km}km
                      </span>
                    ))}
                  </div>
                )}
              </GlassCard>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <GlassCard>
                  <p className="label-eyebrow mb-3">Contributing Factors</p>
                  <ul className="space-y-2 text-xs text-ink-muted">
                    {(result.contributing_factors ?? []).map((f: string, i: number) => (
                      <li key={i} className="flex gap-2">
                        <span className="mt-1 h-1 w-1 shrink-0 rounded-full bg-telemetry" />
                        {f}
                      </li>
                    ))}
                  </ul>
                </GlassCard>

                <GlassCard>
                  <p className="label-eyebrow mb-3">Explainable AI — Feature Importance</p>
                  {(result.feature_importance ?? []).length === 0 ? (
                    <p className="text-xs text-ink-faint">No model was fit for this run (insufficient data) — see Model Transparency below.</p>
                  ) : (
                    <div className="space-y-2">
                      {result.feature_importance.map((f: any) => (
                        <div key={f.feature}>
                          <div className="mb-1 flex justify-between text-[11px] text-ink-muted">
                            <span>{f.label}</span>
                            <span className="font-mono">{(f.importance * 100).toFixed(1)}%</span>
                          </div>
                          <div className="h-1.5 overflow-hidden rounded-full bg-white/5">
                            <div className="h-full rounded-full bg-telemetry" style={{ width: `${f.importance * 100}%` }} />
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </GlassCard>
              </div>

              <GlassCard>
                {(result.recommendations ?? []).length === 0 ? (
                  <>
                    <p className="label-eyebrow mb-2 flex items-center gap-1.5"><ShieldAlert size={12} /> Recommendations</p>
                    <p className="text-xs text-ink-faint">
                      No candidate action's condition was met for this scenario's risk level, population exposure,
                      infrastructure risk, and economic impact — see Model Transparency below.
                    </p>
                  </>
                ) : (
                  <RecommendationList recommendations={result.recommendations as Recommendation[]} title="Recommended Actions" />
                )}
              </GlassCard>

              <GlassCard hud={false} className="text-xs">
                <p className="label-eyebrow mb-2">Model Transparency</p>
                <div className="grid grid-cols-2 gap-3 font-mono text-[11px] text-ink-muted sm:grid-cols-4">
                  <div>
                    <p className="text-ink-faint">Model type</p>
                    <p className="text-ink-primary">{result.model_metadata?.model_type ?? '—'}</p>
                  </div>
                  <div>
                    <p className="text-ink-faint">Training samples</p>
                    <p className="text-ink-primary">{result.model_metadata?.n_samples ?? '—'}</p>
                  </div>
                  <div>
                    <p className="text-ink-faint">Validation MAE</p>
                    <p className="text-ink-primary">{result.model_metadata?.mae ?? 'unvalidated'}</p>
                  </div>
                  <div>
                    <p className="text-ink-faint">Validation R²</p>
                    <p className="text-ink-primary">{result.model_metadata?.r2 ?? 'unvalidated'}</p>
                  </div>
                  <div>
                    <p className="text-ink-faint">Data coverage</p>
                    <p className="text-ink-primary">
                      {result.model_metadata?.data_coverage?.districts_covered ?? 0} districts,{' '}
                      {result.model_metadata?.data_coverage?.date_range
                        ? `${result.model_metadata.data_coverage.date_range.earliest} → ${result.model_metadata.data_coverage.date_range.latest}`
                        : 'no data yet'}
                    </p>
                  </div>
                  <div>
                    <p className="text-ink-faint">Sufficient data</p>
                    <p className="text-ink-primary">{result.model_metadata?.sufficient_data ? 'yes' : 'no — using historical baseline'}</p>
                  </div>
                </div>
                <p className="mt-3 leading-relaxed text-ink-faint">{result.assumptions?.note}</p>
                {result.assumptions?.economic_assumption_sources?.length > 0 && (
                  <div className="mt-2 space-y-1">
                    {result.assumptions.economic_assumption_sources.map((s: string, i: number) => (
                      <p key={i} className="text-[10px] leading-relaxed text-ink-faint/70">[{i + 1}] {s}</p>
                    ))}
                  </div>
                )}
              </GlassCard>
            </>
          )}
        </div>
      </div>
      )}
    </AppLayout>
  );
}
