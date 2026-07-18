"""
Deterministic flood-physics engine for Simulation Lab's "Manual Parameters"
mode: instant recalculation as a user drags Rainfall/Temperature/River Level/
Population Density/Humidity/Land Cover sliders, with NO randomness and NO
per-keystroke database or ML calls (that's what makes it fast enough to
recompute on every slider tick).

Why deterministic equations here instead of the trained GradientBoostingRegressor
(app/ml/risk_models.py): that model is trained on real historical rainfall/wind/
AQI time series for a specific district and answers "what will this metric
probably be at T+horizon days, given this district's own recent trend" -- it
was never trained on arbitrary user-chosen combinations of river level,
population density, and land cover, so feeding it those would silently
extrapolate miles outside its training distribution and produce a number
that LOOKS like ML but means nothing. A transparent, physically-motivated
formula the user can inspect term-by-term is the more honest choice for an
interactive "what-if" slider tool. (The district-based ML scenario mode in
Simulation Lab is untouched and still uses the trained model -- see
simulation_engine.py.)

Every constant below is either:
  (a) a standard, tabulated engineering coefficient (cited inline), or
  (b) a documented, labeled generic planning assumption used only because
      site-specific survey data (e.g. this exact river's bankfull elevation)
      isn't available -- never a randomly chosen placeholder.

Method summary (each step below maps 1:1 to a line in `compute_flood_scenario`):
  1. Land cover sets a runoff coefficient (rational-method C, NRCS/ASCE
     tabulated ranges) -- how much of the rainfall becomes surface runoff
     rather than infiltrating.
  2. Humidity is used as an antecedent-soil-moisture PROXY (a real soil
     moisture sensor reading isn't ingested by this app -- see
     app.ml.features.MISSING_SIGNALS_BY_DISASTER): higher ambient humidity
     -> soil closer to saturation -> more of the rain runs off instead of
     soaking in.
  3. Temperature above 25°C is applied as a small evaporative loss on
     effective rainfall (higher temperature -> more evaporation before the
     water can pond or run off), capped at 20%.
  4. Land cover also sets a drainage/infiltration capacity (mm) that can be
     absorbed before any of the effective rainfall shows up as standing
     water ("pluvial" contribution to water depth).
  5. River level is compared against a generic bankfull reference (3.0 m --
     labeled explicitly as generic, not a surveyed value for any specific
     river) to get an "overbank" contribution to water depth.
  6. Water depth = river overbank depth + pluvial (rainfall) depth.
  7. Flood probability is a deterministic logistic transform of water depth
     centered on India's NDMA/CWC "minor flooding onset" reference depth --
     this converts a hazard MAGNITUDE into a bounded 0-100 risk-style score,
     it is not a meteorological probability forecast.
  8. Affected population = population density x exposed area, where exposed
     area scales continuously with water depth relative to a reference
     "fully inundated" depth (same idea as EXPOSURE_FRACTION_AT_MAX_RISK in
     simulation_engine.py, generalized to scale off the computed depth
     instead of a fixed disaster-type ceiling).
  9. Economic loss reuses simulation_engine.py's cited per-affected-person
     flood loss figure ($180.53, Hussain et al. 2012), scaled by a land-cover
     asset-exposure multiplier (urban infrastructure/property density carries
     more value at risk per affected person than open agricultural land).
 10. Infrastructure risk is an additive, capped 0-100 score from four real
     inputs (water depth, river overbank stage, land cover's built-infrastructure
     density, and heat stress above 40°C on roads/rail/power lines) -- the
     weights are fixed and documented, not fitted or randomized.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Optional

# ---------------------------------------------------------------------------
# Land cover reference coefficients
# ---------------------------------------------------------------------------
LAND_COVER_TYPES = ("urban", "agricultural", "forest", "wetland", "barren")

# Rational-method runoff coefficient C -- fraction of rainfall that becomes
# surface runoff rather than infiltrating. Typical tabulated ranges (ASCE/NRCS
# TR-55-style rational method references): dense urban/impervious 0.70-0.95,
# cultivated agricultural land 0.30-0.50, forested/wooded 0.10-0.25, wetland/
# already-saturated ground 0.05-0.20, bare/sparse ground 0.45-0.65. One
# representative value per category is used here (not a fitted parameter).
RUNOFF_COEFFICIENT: Dict[str, float] = {
    "urban": 0.80,
    "agricultural": 0.35,
    "forest": 0.15,
    "wetland": 0.10,
    "barren": 0.55,
}

# Approximate additional rainfall (mm) a land cover type can absorb/drain
# before any of the "effective" (post-runoff-coefficient) rainfall shows up
# as standing water -- engineered stormwater drainage capacity for urban
# areas, soil infiltration capacity for the others. Illustrative planning
# figures, used only because this deployment doesn't ingest per-district
# stormwater design capacity or soil infiltration surveys.
DRAINAGE_CAPACITY_MM: Dict[str, float] = {
    "urban": 40.0,
    "agricultural": 60.0,
    "forest": 100.0,
    "wetland": 20.0,
    "barren": 30.0,
}

# 0-1: how much built infrastructure (roads, power, buildings) is exposed in
# this land cover category -- feeds Infrastructure Risk, not water depth.
LAND_COVER_INFRA_EXPOSURE: Dict[str, float] = {
    "urban": 1.00,
    "agricultural": 0.30,
    "forest": 0.10,
    "wetland": 0.20,
    "barren": 0.20,
}

# Relative asset value at risk per affected person, applied on top of the
# cited flood loss-per-person anchor (see simulation_engine.py) -- urban
# property/infrastructure density carries more value at risk per capita than
# open agricultural or forest land, whose losses are mostly agricultural/
# productivity rather than asset destruction.
LAND_COVER_LOSS_MULTIPLIER: Dict[str, float] = {
    "urban": 1.40,
    "agricultural": 0.70,
    "forest": 0.30,
    "wetland": 0.50,
    "barren": 0.60,
}

# Same cited figure used in simulation_engine.py:
# Hussain et al. 2012, "Human impact and financial loss of floods in
# Southeast Asia, 2007-2011" (CRED/EM-DAT-derived):
# https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3507932/
FLOOD_LOSS_PER_AFFECTED_PERSON_USD = 180.53

# Generic reference thresholds -- NOT surveyed for any specific river/site.
# Labeled explicitly rather than presented as site-specific data this app
# doesn't have (this app ingests no per-river gauge/bankfull-elevation data).
BANKFULL_REFERENCE_M = 3.0
# NDMA/CWC-style depth classification commonly treats ~0.3-0.5m as the onset
# of disruptive (minor) flooding; 0.6m is used here as the sigmoid's 50%-risk
# center, i.e. "moderate flooding onset".
CRITICAL_DEPTH_M = 0.6
FLOOD_PROBABILITY_STEEPNESS = 5.8  # logistic steepness (k) -- chosen so 0m depth -> ~3% (not an oddly high floor) and ~1.2m -> ~97%
# Depth at/above which a low-lying area is treated as ~fully inundated for
# the purpose of scaling exposed area -- same modeling idea as
# EXPOSURE_FRACTION_AT_MAX_RISK in simulation_engine.py.
FULL_INUNDATION_REFERENCE_DEPTH_M = 3.0
# Used only when no district area is supplied (Manual Parameters mode can run
# with no district selected) -- a generic small-district/ward reference area.
DEFAULT_REFERENCE_AREA_KM2 = 25.0

# Input ranges accepted; values outside these are clipped, never rejected
# with a crash, so a slider dragged to its limit always returns a sane result.
INPUT_RANGES = {
    "rainfall_mm": (0.0, 500.0),
    "temperature_c": (-10.0, 55.0),
    "river_level_m": (0.0, 15.0),
    "population_density_per_km2": (0.0, 50000.0),
    "humidity_pct": (0.0, 100.0),
}


def _clip(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


@dataclass
class FloodScenarioInputs:
    rainfall_mm: float
    temperature_c: float
    river_level_m: float
    population_density_per_km2: float
    humidity_pct: float
    land_cover: str
    area_km2: Optional[float] = None


def compute_flood_scenario(inputs: FloodScenarioInputs) -> dict:
    """
    Pure function: same inputs always produce exactly the same outputs (no
    randomness, no hidden state, no I/O). Cheap enough (a handful of
    arithmetic operations, no DataFrame/model involved) to call on every
    keystroke/slider tick without noticeable latency.
    """
    land_cover = inputs.land_cover if inputs.land_cover in LAND_COVER_TYPES else "urban"

    rainfall_mm = _clip(inputs.rainfall_mm, *INPUT_RANGES["rainfall_mm"])
    temperature_c = _clip(inputs.temperature_c, *INPUT_RANGES["temperature_c"])
    river_level_m = _clip(inputs.river_level_m, *INPUT_RANGES["river_level_m"])
    population_density = _clip(inputs.population_density_per_km2, *INPUT_RANGES["population_density_per_km2"])
    humidity_pct = _clip(inputs.humidity_pct, *INPUT_RANGES["humidity_pct"])
    area_km2 = inputs.area_km2 if inputs.area_km2 and inputs.area_km2 > 0 else DEFAULT_REFERENCE_AREA_KM2

    # --- Water depth -------------------------------------------------
    runoff_coefficient = RUNOFF_COEFFICIENT[land_cover]
    # Antecedent-soil-moisture PROXY from humidity: 0.6 at 0% humidity (dry
    # soil absorbs more) up to 1.0 at 100% humidity (near-saturated soil,
    # almost all further rain runs off). Documented approximation, not a
    # direct soil-moisture measurement (this app doesn't ingest one).
    saturation_factor = 0.6 + 0.004 * humidity_pct
    # Evaporative loss above 25C, capped at 20% -- a minor secondary effect,
    # not the dominant term.
    evaporation_loss_fraction = _clip((temperature_c - 25.0) * 0.004, 0.0, 0.2)
    effective_rainfall_mm = rainfall_mm * runoff_coefficient * saturation_factor * (1 - evaporation_loss_fraction)

    drainage_capacity_mm = DRAINAGE_CAPACITY_MM[land_cover]
    pluvial_depth_m = max(0.0, effective_rainfall_mm - drainage_capacity_mm) / 1000.0
    river_overbank_depth_m = max(0.0, river_level_m - BANKFULL_REFERENCE_M)
    water_depth_m = round(river_overbank_depth_m + pluvial_depth_m, 3)

    # --- Flood probability --------------------------------------------
    flood_probability_pct = round(
        100.0 / (1.0 + math.exp(-FLOOD_PROBABILITY_STEEPNESS * (water_depth_m - CRITICAL_DEPTH_M))), 1
    )

    # --- Affected population --------------------------------------------
    exposure_fraction = _clip(water_depth_m / FULL_INUNDATION_REFERENCE_DEPTH_M, 0.0, 1.0)
    exposed_area_km2 = round(area_km2 * exposure_fraction, 2)
    affected_population = round(population_density * exposed_area_km2)

    # --- Economic loss --------------------------------------------------
    loss_multiplier = LAND_COVER_LOSS_MULTIPLIER[land_cover]
    economic_loss_usd = round(affected_population * FLOOD_LOSS_PER_AFFECTED_PERSON_USD * loss_multiplier)

    # --- Infrastructure risk (additive, capped 0-100) --------------------
    depth_term = 40.0 * min(1.0, water_depth_m / 2.0)
    river_term = 25.0 * min(1.0, river_overbank_depth_m / 3.0)
    infra_density_term = 20.0 * LAND_COVER_INFRA_EXPOSURE[land_cover]
    heat_term = 15.0 * min(1.0, max(0.0, temperature_c - 40.0) / 10.0)
    infrastructure_risk = round(_clip(depth_term + river_term + infra_density_term + heat_term, 0.0, 100.0), 1)

    return {
        "inputs": {
            "rainfall_mm": rainfall_mm,
            "temperature_c": temperature_c,
            "river_level_m": river_level_m,
            "population_density_per_km2": population_density,
            "humidity_pct": humidity_pct,
            "land_cover": land_cover,
            "area_km2": area_km2,
        },
        "water_depth_m": water_depth_m,
        "flood_probability_pct": flood_probability_pct,
        "affected_population": affected_population,
        "economic_loss_usd": economic_loss_usd,
        "infrastructure_risk": infrastructure_risk,
        "breakdown": {
            "river_overbank_depth_m": round(river_overbank_depth_m, 3),
            "pluvial_depth_m": round(pluvial_depth_m, 3),
            "effective_rainfall_mm": round(effective_rainfall_mm, 1),
            "runoff_coefficient": runoff_coefficient,
            "saturation_factor": round(saturation_factor, 3),
            "evaporation_loss_fraction": round(evaporation_loss_fraction, 3),
            "drainage_capacity_mm": drainage_capacity_mm,
            "exposed_area_km2": exposed_area_km2,
            "exposure_fraction": round(exposure_fraction, 3),
            "loss_multiplier": loss_multiplier,
            "infrastructure_risk_terms": {
                "water_depth_contribution": round(depth_term, 1),
                "river_overbank_contribution": round(river_term, 1),
                "land_cover_infra_density_contribution": round(infra_density_term, 1),
                "heat_stress_contribution": round(heat_term, 1),
            },
        },
        "method": "deterministic_flood_physics_v1",
        "assumptions": {
            "bankfull_reference_m": BANKFULL_REFERENCE_M,
            "critical_depth_m_for_50pct_probability": CRITICAL_DEPTH_M,
            "full_inundation_reference_depth_m": FULL_INUNDATION_REFERENCE_DEPTH_M,
            "used_default_reference_area": inputs.area_km2 is None or inputs.area_km2 <= 0,
            "note": (
                "All figures are deterministic outputs of documented engineering formulas "
                "(rational-method runoff coefficients, a logistic depth-to-probability transform, "
                "and the same cited per-capita flood loss figure used elsewhere in this app) -- "
                "no random numbers or ML model are involved in this calculation. River bankfull "
                "level and (when no district is selected) exposed area are generic planning "
                "references, not site-surveyed values."
            ),
        },
    }
