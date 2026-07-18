// Mirrors app/services/flood_physics.py EXACTLY (same constants, same
// formulas) -- keep in sync manually, same convention as types/api.ts.
//
// This exists so Simulation Lab's Manual Parameters sliders recalculate
// Flood Probability / Affected Population / Economic Loss / Water Depth /
// Infrastructure Risk locally, with zero network round-trip, as the user
// drags a slider. The backend's /simulation/quick-flood endpoint runs the
// identical formulas in Python (used by the "Save / Share scenario" action
// and by any other client), so results always match whichever path is used.
//
// Every number here is a deterministic function of the six inputs -- no
// Math.random anywhere in this file, and none should ever be added.

export type LandCover = 'urban' | 'agricultural' | 'forest' | 'wetland' | 'barren';

export const LAND_COVER_TYPES: LandCover[] = ['urban', 'agricultural', 'forest', 'wetland', 'barren'];

export const LAND_COVER_LABELS: Record<LandCover, string> = {
  urban: 'Urban / Built-up',
  agricultural: 'Agricultural',
  forest: 'Forest',
  wetland: 'Wetland',
  barren: 'Barren / Sparse',
};

// Rational-method runoff coefficient C (ASCE/NRCS-style tabulated ranges).
const RUNOFF_COEFFICIENT: Record<LandCover, number> = {
  urban: 0.8,
  agricultural: 0.35,
  forest: 0.15,
  wetland: 0.1,
  barren: 0.55,
};

// Illustrative drainage/infiltration capacity (mm) before effective rainfall
// becomes standing water.
const DRAINAGE_CAPACITY_MM: Record<LandCover, number> = {
  urban: 40,
  agricultural: 60,
  forest: 100,
  wetland: 20,
  barren: 30,
};

// 0-1: built-infrastructure exposure, feeds Infrastructure Risk only.
const LAND_COVER_INFRA_EXPOSURE: Record<LandCover, number> = {
  urban: 1.0,
  agricultural: 0.3,
  forest: 0.1,
  wetland: 0.2,
  barren: 0.2,
};

// Relative asset-value-at-risk multiplier on the cited per-capita loss anchor.
const LAND_COVER_LOSS_MULTIPLIER: Record<LandCover, number> = {
  urban: 1.4,
  agricultural: 0.7,
  forest: 0.3,
  wetland: 0.5,
  barren: 0.6,
};

// Hussain et al. 2012 (CRED/EM-DAT-derived), same anchor used in
// simulation_engine.py / flood_physics.py.
const FLOOD_LOSS_PER_AFFECTED_PERSON_USD = 180.53;

const BANKFULL_REFERENCE_M = 3.0;
const CRITICAL_DEPTH_M = 0.6;
const FLOOD_PROBABILITY_STEEPNESS = 5.8;
const FULL_INUNDATION_REFERENCE_DEPTH_M = 3.0;
const DEFAULT_REFERENCE_AREA_KM2 = 25;

export const INPUT_RANGES = {
  rainfall_mm: { min: 0, max: 500, step: 5, default: 80 },
  temperature_c: { min: -10, max: 55, step: 0.5, default: 30 },
  river_level_m: { min: 0, max: 15, step: 0.1, default: 2.5 },
  population_density_per_km2: { min: 0, max: 50000, step: 100, default: 3000 },
  humidity_pct: { min: 0, max: 100, step: 1, default: 65 },
} as const;

function clip(value: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(hi, value));
}

export interface FloodScenarioInputs {
  rainfallMm: number;
  temperatureC: number;
  riverLevelM: number;
  populationDensityPerKm2: number;
  humidityPct: number;
  landCover: LandCover;
  areaKm2?: number | null;
}

export interface FloodScenarioResult {
  waterDepthM: number;
  floodProbabilityPct: number;
  affectedPopulation: number;
  economicLossUsd: number;
  infrastructureRisk: number;
  method: 'deterministic_flood_physics_v1';
  breakdown: {
    riverOverbankDepthM: number;
    pluvialDepthM: number;
    effectiveRainfallMm: number;
    runoffCoefficient: number;
    saturationFactor: number;
    evaporationLossFraction: number;
    drainageCapacityMm: number;
    exposedAreaKm2: number;
    exposureFraction: number;
    lossMultiplier: number;
    infrastructureRiskTerms: {
      waterDepthContribution: number;
      riverOverbankContribution: number;
      landCoverInfraDensityContribution: number;
      heatStressContribution: number;
    };
  };
  usedDefaultReferenceArea: boolean;
}

/**
 * Pure function -- same inputs always produce exactly the same outputs.
 * Cheap enough (a dozen arithmetic ops) to call on every slider tick /
 * keystroke via useMemo, with no debounce needed.
 */
export function computeFloodScenario(inputs: FloodScenarioInputs): FloodScenarioResult {
  const rainfallMm = clip(inputs.rainfallMm, INPUT_RANGES.rainfall_mm.min, INPUT_RANGES.rainfall_mm.max);
  const temperatureC = clip(inputs.temperatureC, INPUT_RANGES.temperature_c.min, INPUT_RANGES.temperature_c.max);
  const riverLevelM = clip(inputs.riverLevelM, INPUT_RANGES.river_level_m.min, INPUT_RANGES.river_level_m.max);
  const populationDensity = clip(
    inputs.populationDensityPerKm2,
    INPUT_RANGES.population_density_per_km2.min,
    INPUT_RANGES.population_density_per_km2.max
  );
  const humidityPct = clip(inputs.humidityPct, INPUT_RANGES.humidity_pct.min, INPUT_RANGES.humidity_pct.max);
  const landCover: LandCover = LAND_COVER_TYPES.includes(inputs.landCover) ? inputs.landCover : 'urban';
  const usedDefaultReferenceArea = !inputs.areaKm2 || inputs.areaKm2 <= 0;
  const areaKm2 = usedDefaultReferenceArea ? DEFAULT_REFERENCE_AREA_KM2 : (inputs.areaKm2 as number);

  // --- Water depth ---
  const runoffCoefficient = RUNOFF_COEFFICIENT[landCover];
  const saturationFactor = 0.6 + 0.004 * humidityPct;
  const evaporationLossFraction = clip((temperatureC - 25) * 0.004, 0, 0.2);
  const effectiveRainfallMm = rainfallMm * runoffCoefficient * saturationFactor * (1 - evaporationLossFraction);

  const drainageCapacityMm = DRAINAGE_CAPACITY_MM[landCover];
  const pluvialDepthM = Math.max(0, effectiveRainfallMm - drainageCapacityMm) / 1000;
  const riverOverbankDepthM = Math.max(0, riverLevelM - BANKFULL_REFERENCE_M);
  const waterDepthM = round(riverOverbankDepthM + pluvialDepthM, 3);

  // --- Flood probability ---
  const floodProbabilityPct = round(
    100 / (1 + Math.exp(-FLOOD_PROBABILITY_STEEPNESS * (waterDepthM - CRITICAL_DEPTH_M))),
    1
  );

  // --- Affected population ---
  const exposureFraction = clip(waterDepthM / FULL_INUNDATION_REFERENCE_DEPTH_M, 0, 1);
  const exposedAreaKm2 = round(areaKm2 * exposureFraction, 2);
  const affectedPopulation = Math.round(populationDensity * exposedAreaKm2);

  // --- Economic loss ---
  const lossMultiplier = LAND_COVER_LOSS_MULTIPLIER[landCover];
  const economicLossUsd = Math.round(affectedPopulation * FLOOD_LOSS_PER_AFFECTED_PERSON_USD * lossMultiplier);

  // --- Infrastructure risk ---
  const depthTerm = 40 * Math.min(1, waterDepthM / 2.0);
  const riverTerm = 25 * Math.min(1, riverOverbankDepthM / 3.0);
  const infraDensityTerm = 20 * LAND_COVER_INFRA_EXPOSURE[landCover];
  const heatTerm = 15 * Math.min(1, Math.max(0, temperatureC - 40) / 10.0);
  const infrastructureRisk = round(clip(depthTerm + riverTerm + infraDensityTerm + heatTerm, 0, 100), 1);

  return {
    waterDepthM,
    floodProbabilityPct,
    affectedPopulation,
    economicLossUsd,
    infrastructureRisk,
    method: 'deterministic_flood_physics_v1',
    breakdown: {
      riverOverbankDepthM: round(riverOverbankDepthM, 3),
      pluvialDepthM: round(pluvialDepthM, 3),
      effectiveRainfallMm: round(effectiveRainfallMm, 1),
      runoffCoefficient,
      saturationFactor: round(saturationFactor, 3),
      evaporationLossFraction: round(evaporationLossFraction, 3),
      drainageCapacityMm,
      exposedAreaKm2,
      exposureFraction: round(exposureFraction, 3),
      lossMultiplier,
      infrastructureRiskTerms: {
        waterDepthContribution: round(depthTerm, 1),
        riverOverbankContribution: round(riverTerm, 1),
        landCoverInfraDensityContribution: round(infraDensityTerm, 1),
        heatStressContribution: round(heatTerm, 1),
      },
    },
    usedDefaultReferenceArea,
  };
}

function round(value: number, decimals: number): number {
  const factor = 10 ** decimals;
  return Math.round(value * factor) / factor;
}
