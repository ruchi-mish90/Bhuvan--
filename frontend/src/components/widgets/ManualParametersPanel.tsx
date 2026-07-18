import { useEffect, useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import GlassCard from '../ui/GlassCard';
import { cn } from '../../lib/utils';
import { useDistricts } from '../../hooks/useDistricts';
import {
  computeFloodScenario,
  INPUT_RANGES,
  LAND_COVER_LABELS,
  LAND_COVER_TYPES,
  LandCover,
} from '../../lib/floodPhysics';
import { Droplets, Thermometer, Waves, Users, Wind, TreePine, Info } from 'lucide-react';

function fmtUsd(n: number) {
  if (n >= 1_000_000) return `$${(n / 1_000_000).toFixed(2)}M`;
  if (n >= 1_000) return `$${(n / 1_000).toFixed(1)}K`;
  return `$${n}`;
}

function fmtInt(n: number) {
  return n.toLocaleString('en-IN');
}

function riskTint(pct: number) {
  if (pct >= 75) return 'text-sat-red';
  if (pct >= 45) return 'text-signal';
  if (pct >= 20) return 'text-sat-amber';
  return 'text-sat-green';
}

function riskBarColor(pct: number) {
  if (pct >= 75) return 'bg-sat-red';
  if (pct >= 45) return 'bg-signal';
  if (pct >= 20) return 'bg-sat-amber';
  return 'bg-sat-green';
}

interface SliderRowProps {
  icon: React.ReactNode;
  label: string;
  value: number;
  unit: string;
  min: number;
  max: number;
  step: number;
  onChange: (v: number) => void;
  hint?: string;
}

function SliderRow({ icon, label, value, unit, min, max, step, onChange, hint }: SliderRowProps) {
  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between text-xs text-ink-muted">
        <span className="flex items-center gap-1.5">
          {icon}
          {label}
        </span>
        <span className="font-mono text-ink-primary">
          {value}
          {unit}
        </span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full accent-telemetry"
      />
      {hint && <p className="mt-1 text-[10px] text-ink-faint">{hint}</p>}
    </div>
  );
}

/**
 * Manual Parameters mode: direct physical-input sliders that recalculate
 * Flood Probability / Affected Population / Economic Loss / Water Depth /
 * Infrastructure Risk instantly, entirely client-side (see lib/floodPhysics.ts,
 * a line-for-line mirror of app/services/flood_physics.py). No network call
 * happens as you drag a slider -- that's what keeps this fast. The backend
 * endpoint (/simulation/quick-flood) runs the identical formulas for saved
 * scenarios/reports, so numbers never drift between the two.
 *
 * Distinct from the ML District Scenario mode elsewhere on this page, which
 * trains/queries a real regression model against historical data for one
 * specific district. This mode is a pure "what-if" tool: it never touches
 * the ML model, since that model was never trained on arbitrary user-chosen
 * river levels / population densities / land cover combinations.
 */
export default function ManualParametersPanel() {
  const districts = useDistricts();
  const [districtId, setDistrictId] = useState<string>('__custom__');
  const [rainfallMm, setRainfallMm] = useState<number>(INPUT_RANGES.rainfall_mm.default);
  const [temperatureC, setTemperatureC] = useState<number>(INPUT_RANGES.temperature_c.default);
  const [riverLevelM, setRiverLevelM] = useState<number>(INPUT_RANGES.river_level_m.default);
  const [populationDensity, setPopulationDensity] = useState<number>(INPUT_RANGES.population_density_per_km2.default);
  const [humidityPct, setHumidityPct] = useState<number>(INPUT_RANGES.humidity_pct.default);
  const [landCover, setLandCover] = useState<LandCover>('urban');

  const selectedDistrict = (districts.data ?? []).find((d) => d.id === districtId);
  const areaKm2 = selectedDistrict?.area_sq_km ?? null;

  // Prefill population density from the selected district's real
  // population/area (still fully editable afterwards -- a starting point,
  // not a lock).
  useEffect(() => {
    if (selectedDistrict?.population && selectedDistrict?.area_sq_km) {
      setPopulationDensity(Math.round(selectedDistrict.population / selectedDistrict.area_sq_km));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [districtId]);

  const result = useMemo(
    () =>
      computeFloodScenario({
        rainfallMm,
        temperatureC,
        riverLevelM,
        populationDensityPerKm2: populationDensity,
        humidityPct,
        landCover,
        areaKm2,
      }),
    [rainfallMm, temperatureC, riverLevelM, populationDensity, humidityPct, landCover, areaKm2]
  );

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-[360px_1fr]">
      <GlassCard>
        <p className="label-eyebrow flex items-center gap-1.5">
          <Droplets size={12} /> Manual Parameters
        </p>
        <div className="mt-4 space-y-5">
          <div>
            <p className="mb-2 text-xs text-ink-muted">Prefill from district (optional)</p>
            <select
              value={districtId}
              onChange={(e) => setDistrictId(e.target.value)}
              className="w-full rounded-lg border border-glass-border bg-void-600 px-3 py-2.5 text-sm text-ink-primary focus:outline-none focus:border-telemetry/40"
            >
              <option value="__custom__">Custom (no district)</option>
              {(districts.data ?? []).map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}, {d.state}
                </option>
              ))}
            </select>
            {!areaKm2 && (
              <p className="mt-1 text-[10px] text-ink-faint">
                No district area available — using a 25km² generic reference area for the exposed-area calculation.
              </p>
            )}
          </div>

          <SliderRow
            icon={<Droplets size={13} />}
            label="Rainfall"
            value={rainfallMm}
            unit=" mm"
            min={INPUT_RANGES.rainfall_mm.min}
            max={INPUT_RANGES.rainfall_mm.max}
            step={INPUT_RANGES.rainfall_mm.step}
            onChange={setRainfallMm}
            hint="24-hour cumulative rainfall"
          />
          <SliderRow
            icon={<Thermometer size={13} />}
            label="Temperature"
            value={temperatureC}
            unit="°C"
            min={INPUT_RANGES.temperature_c.min}
            max={INPUT_RANGES.temperature_c.max}
            step={INPUT_RANGES.temperature_c.step}
            onChange={setTemperatureC}
          />
          <SliderRow
            icon={<Waves size={13} />}
            label="River Level"
            value={riverLevelM}
            unit=" m"
            min={INPUT_RANGES.river_level_m.min}
            max={INPUT_RANGES.river_level_m.max}
            step={INPUT_RANGES.river_level_m.step}
            onChange={setRiverLevelM}
            hint="Gauge height; overbank stress begins above the 3.0m generic bankfull reference"
          />
          <SliderRow
            icon={<Users size={13} />}
            label="Population Density"
            value={populationDensity}
            unit="/km²"
            min={INPUT_RANGES.population_density_per_km2.min}
            max={INPUT_RANGES.population_density_per_km2.max}
            step={INPUT_RANGES.population_density_per_km2.step}
            onChange={setPopulationDensity}
          />
          <SliderRow
            icon={<Wind size={13} />}
            label="Humidity"
            value={humidityPct}
            unit="%"
            min={INPUT_RANGES.humidity_pct.min}
            max={INPUT_RANGES.humidity_pct.max}
            step={INPUT_RANGES.humidity_pct.step}
            onChange={setHumidityPct}
            hint="Used as an antecedent soil-moisture proxy"
          />

          <div>
            <p className="mb-2 flex items-center gap-1.5 text-xs text-ink-muted">
              <TreePine size={13} /> Land Cover
            </p>
            <div className="grid grid-cols-2 gap-2">
              {LAND_COVER_TYPES.map((lc) => (
                <button
                  key={lc}
                  onClick={() => setLandCover(lc)}
                  className={cn(
                    'rounded-lg border px-2 py-2 text-[11px] transition-colors',
                    landCover === lc
                      ? 'border-telemetry/50 bg-telemetry/10 text-telemetry'
                      : 'border-glass-border text-ink-muted hover:text-ink-primary'
                  )}
                >
                  {LAND_COVER_LABELS[lc]}
                </button>
              ))}
            </div>
          </div>

          <p className="flex items-start gap-2 text-[11px] leading-relaxed text-ink-faint">
            <Info size={12} className="mt-0.5 shrink-0 text-telemetry" />
            Recalculates instantly from documented engineering equations as you move each slider — no
            randomness, no network round-trip, no ML model (see the assumptions panel for the exact formulas).
          </p>
        </div>
      </GlassCard>

      <div className="flex flex-col gap-4">
        <GlassCard>
          <p className="label-eyebrow mb-4">Live Scenario Outputs</p>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
            <div>
              <p className="text-[11px] text-ink-faint">Water Depth</p>
              <p className="font-display text-2xl font-semibold text-telemetry">
                {result.waterDepthM}
                <span className="text-sm text-ink-faint"> m</span>
              </p>
            </div>
            <div>
              <p className="text-[11px] text-ink-faint">Flood Probability</p>
              <p className={cn('font-display text-2xl font-semibold', riskTint(result.floodProbabilityPct))}>
                {result.floodProbabilityPct}
                <span className="text-sm text-ink-faint">%</span>
              </p>
            </div>
            <div>
              <p className="text-[11px] text-ink-faint">Infrastructure Risk</p>
              <p className={cn('font-display text-2xl font-semibold', riskTint(result.infrastructureRisk))}>
                {result.infrastructureRisk}
                <span className="text-sm text-ink-faint">/100</span>
              </p>
            </div>
            <div>
              <p className="text-[11px] text-ink-faint">Affected Population</p>
              <p className="font-display text-2xl font-semibold text-ink-primary">{fmtInt(result.affectedPopulation)}</p>
            </div>
            <div>
              <p className="text-[11px] text-ink-faint">Economic Loss</p>
              <p className="font-display text-2xl font-semibold text-ink-primary">{fmtUsd(result.economicLossUsd)}</p>
            </div>
            <div>
              <p className="text-[11px] text-ink-faint">Exposed Area</p>
              <p className="font-display text-2xl font-semibold text-ink-primary">
                {result.breakdown.exposedAreaKm2}
                <span className="text-sm text-ink-faint"> km²</span>
              </p>
            </div>
          </div>

          <div className="mt-5 h-2 w-full overflow-hidden rounded-full bg-white/5">
            <motion.div
              key={result.floodProbabilityPct}
              initial={{ width: 0 }}
              animate={{ width: `${result.floodProbabilityPct}%` }}
              transition={{ duration: 0.4, ease: 'easeOut' }}
              className={cn('h-full rounded-full', riskBarColor(result.floodProbabilityPct))}
            />
          </div>
        </GlassCard>

        <GlassCard>
          <p className="label-eyebrow mb-3">Why? — Water Depth Breakdown</p>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="rounded-lg border border-glass-border bg-white/[0.02] p-3">
              <p className="text-[11px] text-ink-faint">River overbank contribution</p>
              <p className="mt-0.5 font-mono text-sm text-ink-primary">{result.breakdown.riverOverbankDepthM} m</p>
              <p className="mt-1 text-[10px] text-ink-faint">River level above the 3.0m generic bankfull reference</p>
            </div>
            <div className="rounded-lg border border-glass-border bg-white/[0.02] p-3">
              <p className="text-[11px] text-ink-faint">Pluvial (rainfall) contribution</p>
              <p className="mt-0.5 font-mono text-sm text-ink-primary">{result.breakdown.pluvialDepthM} m</p>
              <p className="mt-1 text-[10px] text-ink-faint">
                {result.breakdown.effectiveRainfallMm}mm effective rainfall after runoff/soil-saturation/evaporation
                adjustments, minus {result.breakdown.drainageCapacityMm}mm drainage capacity
              </p>
            </div>
          </div>

          <p className="label-eyebrow mb-3 mt-5">Why? — Infrastructure Risk Breakdown</p>
          <div className="space-y-2">
            {[
              { label: 'Water depth stress', value: result.breakdown.infrastructureRiskTerms.waterDepthContribution, max: 40 },
              { label: 'River overbank stress', value: result.breakdown.infrastructureRiskTerms.riverOverbankContribution, max: 25 },
              { label: 'Built infrastructure density', value: result.breakdown.infrastructureRiskTerms.landCoverInfraDensityContribution, max: 20 },
              { label: 'Heat stress (>40°C)', value: result.breakdown.infrastructureRiskTerms.heatStressContribution, max: 15 },
            ].map((term) => (
              <div key={term.label}>
                <div className="mb-1 flex justify-between text-[11px] text-ink-muted">
                  <span>{term.label}</span>
                  <span className="font-mono">
                    {term.value} / {term.max}
                  </span>
                </div>
                <div className="h-1.5 overflow-hidden rounded-full bg-white/5">
                  <div className="h-full rounded-full bg-telemetry" style={{ width: `${(term.value / term.max) * 100}%` }} />
                </div>
              </div>
            ))}
          </div>

          <p className="mt-4 border-t border-glass-border pt-3 text-[11px] leading-relaxed text-ink-faint">
            Runoff coefficient {result.breakdown.runoffCoefficient} · soil-saturation factor{' '}
            {result.breakdown.saturationFactor} (humidity proxy) · evaporation loss{' '}
            {(result.breakdown.evaporationLossFraction * 100).toFixed(1)}% · loss multiplier{' '}
            {result.breakdown.lossMultiplier}× applied to the cited $180.53/affected-person flood loss figure
            (Hussain et al. 2012). {result.usedDefaultReferenceArea && 'Using the 25km² generic reference area since no district area was available.'}
          </p>
        </GlassCard>
      </div>
    </div>
  );
}
