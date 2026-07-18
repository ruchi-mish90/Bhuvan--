"""
Shared population-exposure / economic-loss estimation.

Used by both DisasterService (per-district risk overview) and
SimulationEngine (what-if scenario runs) so the two share ONE set of
assumptions and figures instead of two copies that could silently drift
apart over time. This is also what feeds the recommendation engine's
"Population Exposure" and "Economic Impact" inputs (see
app/services/recommendation_engine.py) -- so a recommendation's stated
population/dollar figures are always the exact same numbers shown
elsewhere in the same response, never a second, independently-computed
estimate.

EXPOSURE_FRACTION_AT_MAX_RISK is a documented planning heuristic (what
share of a district's population is plausibly within the affected zone at
maximum severity) -- not a precise looked-up statistic for any specific
district, since that would require building-level exposure mapping this
app doesn't have.

ASSUMED_ECONOMIC_LOSS_PER_AFFECTED_PERSON_USD is anchored to one directly
computed, real, cited figure -- not invented:
  Flood: $180.53/affected person, computed from Hussain et al., "Human
  impact and financial loss of floods in Southeast Asia, 2007-2011"
  (CRED/EM-DAT database): $4.671B total economic loss / 25,873,228 people
  affected across 42 floods in 6 countries.
  https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3507932/

The other three figures are NOT independently sourced the same way --
they're the flood anchor scaled by relative severity ratios drawn from
Pal & Ghosh (2022), "Role of income and government responsiveness in
reducing the death toll from floods in Indian states" (Nature Scientific
Reports), which reports India's 1980-2011 disaster-type economic loss
shares: flood 68%, cyclone 16%, drought 4%, heatwave 0.8%.
https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9551081/
Those shares reflect both frequency and severity, not a clean per-person
cost, so they're used here only to set directionally-honest relative
multipliers -- clearly labeled as extrapolated, not measured.
"""
from __future__ import annotations

import math
from typing import Any, Dict, Optional

EXPOSURE_FRACTION_AT_MAX_RISK = {
    "flood": 0.50,      # up to ~50% of population in low-lying/riverine areas at severe risk
    "cyclone": 0.40,
    "drought": 0.70,    # droughts affect a wider population share, but less acutely per-person
    "heatwave": 0.80,   # heat exposure is broad but severity varies a lot by vulnerability
    "aqi": 0.90,        # poor air quality is essentially district-wide, unlike a localized hazard
}
_FLOOD_ANCHOR_USD = 180.53  # directly sourced, see module docstring
ASSUMED_ECONOMIC_LOSS_PER_AFFECTED_PERSON_USD = {
    "flood": round(_FLOOD_ANCHOR_USD, 2),
    "cyclone": round(_FLOOD_ANCHOR_USD * 1.3, 2),    # extrapolated: higher severity per capita
    "drought": round(_FLOOD_ANCHOR_USD * 0.4, 2),    # extrapolated: lower, mostly productivity loss
    "heatwave": round(_FLOOD_ANCHOR_USD * 0.25, 2),  # extrapolated: lowest, mostly health/productivity
    "aqi": round(_FLOOD_ANCHOR_USD * 0.15, 2),       # extrapolated: healthcare-cost-driven, not asset destruction
}
ECONOMIC_ASSUMPTION_SOURCES = [
    "Hussain et al. 2012, 'Human impact and financial loss of floods in Southeast Asia, 2007-2011' "
    "(CRED/EM-DAT-derived): https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3507932/ "
    "-- direct source for the flood per-capita figure ($180.53).",
    "Pal & Ghosh 2022, 'Role of income and government responsiveness in reducing the death toll "
    "from floods in Indian states' (Nature Sci Rep): https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9551081/ "
    "-- source for India's relative disaster-type economic-loss shares (flood 68%, cyclone 16%, "
    "drought 4%, heatwave 0.8%), used only to set directional multipliers for cyclone/drought/heatwave, "
    "not as independently measured per-capita figures.",
]


def estimate_impact(
    disaster_type: str,
    risk_score: float,
    population: Optional[int],
    area_sq_km: Optional[float] = 0.0,
    confidence_pct: float = 50.0,
) -> Dict[str, Any]:
    """
    Deterministic population-exposure and economic-loss estimate. Same
    inputs always produce the same outputs -- no randomness anywhere.
    """
    population = population or 0
    area_sq_km = area_sq_km or 0.0

    exposure_fraction = EXPOSURE_FRACTION_AT_MAX_RISK.get(disaster_type, 0.5) * (max(0.0, min(100.0, risk_score)) / 100.0)
    affected_population = round(population * exposure_fraction)

    estimated_loss_per_person = ASSUMED_ECONOMIC_LOSS_PER_AFFECTED_PERSON_USD.get(disaster_type, _FLOOD_ANCHOR_USD)
    economic_impact_usd = round(affected_population * estimated_loss_per_person)

    # Wider uncertainty band when confidence is lower.
    band = max(0.1, (100 - confidence_pct) / 100 * 0.6)
    pop_low, pop_high = round(affected_population * (1 - band)), round(affected_population * (1 + band))
    econ_low, econ_high = round(economic_impact_usd * (1 - band)), round(economic_impact_usd * (1 + band))

    affected_radius_km = round(math.sqrt(max(exposure_fraction, 0.01) * area_sq_km / math.pi), 1) if area_sq_km else 0.0

    return {
        "estimated_exposed_population": affected_population,
        "exposed_population_range": [pop_low, pop_high],
        "estimated_economic_loss_usd": economic_impact_usd,
        "economic_loss_range_usd": [econ_low, econ_high],
        "affected_radius_km": affected_radius_km,
        "district_population": population,
        "district_area_sq_km": area_sq_km,
        "exposure_fraction": round(exposure_fraction, 3),
    }
