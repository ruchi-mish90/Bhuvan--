"""
Modular, context-aware disaster recommendation engine.

Replaces a flat disaster_type+risk_level-only lookup table (which returned
the identical static list for every "High flood risk" prediction regardless
of anything else) with a real rule-based expert system: each candidate
action is gated behind an explicit, documented condition evaluated against
the ACTUAL prediction results for this specific district and scenario --
Disaster Type, Risk Level, Population Exposure, Infrastructure Risk, and
Economic Impact. Two "High" flood predictions with different population/
infrastructure profiles will surface a DIFFERENT set of actions, because
they should.

Design:
  RecommendationRule = (id, category, priority, condition(ctx) -> bool,
  action text, reason(ctx) -> str). `condition` decides whether this action
  is relevant to THIS prediction; `reason` renders an explanation using the
  actual numbers that triggered it (e.g. "42,300 people (18% of the
  district) are projected to be affected -- above the 15% large-scale
  threshold"), so every recommendation is traceable back to real inputs,
  never a canned sentence.

Modularity: adding a new disaster type or a new candidate action means
adding one `RecommendationRule` entry to RULES_BY_DISASTER -- nothing else
in the engine or its callers needs to change.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

# --- Documented thresholds (all deterministic, none fitted/tuned) ----------

# Share of a district's population above which large-scale sheltering/
# evacuation logistics (buses, camps, multi-ward coordination) are warranted
# rather than localized response.
LARGE_EXPOSURE_PCT_THRESHOLD = 15.0
MODERATE_EXPOSURE_PCT_THRESHOLD = 5.0
# Absolute floor so a small-population district with a high % share, or a
# huge district with a modest % share, both still get flagged appropriately
# -- an OR against the percentage thresholds above, not a replacement.
LARGE_EXPOSURE_COUNT_THRESHOLD = 5_000
MODERATE_EXPOSURE_COUNT_THRESHOLD = 1_000

INFRA_RISK_HIGH_THRESHOLD = 60.0
INFRA_RISK_MODERATE_THRESHOLD = 35.0

# Absolute USD reference tiers. This app doesn't ingest a per-district GDP
# baseline to normalize against, so these are fixed reference points rather
# than a district-relative percentage.
ECONOMIC_LOSS_HIGH_USD = 5_000_000
ECONOMIC_LOSS_MODERATE_USD = 500_000

RISK_LEVEL_ORDER = {"low": 0, "moderate": 1, "high": 2, "severe": 3}
PRIORITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}

# How directly each disaster type stresses BUILT infrastructure (roads,
# power, embankments, buildings) per unit of population-density exposure --
# floods/cyclones cause direct physical/structural damage, heatwaves stress
# the power grid (AC load) and can buckle rail/roads, droughts have the
# least direct infrastructure impact (mostly agricultural/water-system
# strain rather than structural damage).
DISASTER_INFRA_SENSITIVITY = {
    "flood": 1.0,
    "cyclone": 0.9,
    "heatwave": 0.6,
    "drought": 0.3,
    "aqi": 0.2,
}
# "Dense urban" reference density used only to normalize population density
# into a 0-100 scale for the infrastructure-risk proxy below.
DENSE_URBAN_REFERENCE_DENSITY_PER_KM2 = 5000.0


def estimate_infrastructure_risk_proxy(disaster_type: str, risk_score: float, population_density_per_km2: float) -> float:
    """
    Deterministic infrastructure-risk PROXY (0-100), used wherever a real
    computed infrastructure risk isn't available (e.g. DisasterService's
    per-district overview and SimulationEngine's ML scenario path don't
    have land-cover/river-gauge inputs -- only Simulation Lab's Manual
    Parameters mode does, via app.services.flood_physics, which should be
    used directly instead of this proxy whenever it's available).

    Combines the hazard's own severity (dominant term) with how population-
    dense the area is (denser areas have more built infrastructure exposed)
    and how directly this disaster type tends to damage infrastructure.
    """
    density_score = min(100.0, max(0.0, population_density_per_km2) / DENSE_URBAN_REFERENCE_DENSITY_PER_KM2 * 100.0)
    sensitivity = DISASTER_INFRA_SENSITIVITY.get(disaster_type, 0.5)
    infra_risk = 0.65 * max(0.0, min(100.0, risk_score)) + 0.35 * density_score * sensitivity
    return round(max(0.0, min(100.0, infra_risk)), 1)


@dataclass
class RecommendationContext:
    disaster_type: str
    risk_score: float
    risk_level: str  # "low" | "moderate" | "high" | "severe"
    affected_population: int
    district_population: int
    infrastructure_risk: float  # 0-100
    economic_loss_usd: float
    confidence_pct: Optional[float] = None

    @property
    def population_exposure_pct(self) -> float:
        if self.district_population <= 0:
            return 0.0
        return round(min(100.0, (self.affected_population / self.district_population) * 100), 1)

    def risk_at_least(self, level: str) -> bool:
        return RISK_LEVEL_ORDER.get(self.risk_level, 0) >= RISK_LEVEL_ORDER.get(level, 0)

    @property
    def large_population_exposure(self) -> bool:
        return self.population_exposure_pct >= LARGE_EXPOSURE_PCT_THRESHOLD or self.affected_population >= LARGE_EXPOSURE_COUNT_THRESHOLD

    @property
    def moderate_population_exposure(self) -> bool:
        return self.population_exposure_pct >= MODERATE_EXPOSURE_PCT_THRESHOLD or self.affected_population >= MODERATE_EXPOSURE_COUNT_THRESHOLD

    @property
    def high_infrastructure_risk(self) -> bool:
        return self.infrastructure_risk >= INFRA_RISK_HIGH_THRESHOLD

    @property
    def moderate_infrastructure_risk(self) -> bool:
        return self.infrastructure_risk >= INFRA_RISK_MODERATE_THRESHOLD

    @property
    def high_economic_impact(self) -> bool:
        return self.economic_loss_usd >= ECONOMIC_LOSS_HIGH_USD

    @property
    def moderate_economic_impact(self) -> bool:
        return self.economic_loss_usd >= ECONOMIC_LOSS_MODERATE_USD


@dataclass
class RecommendationRule:
    id: str
    category: str  # evacuation | resource_deployment | infrastructure | public_safety | monitoring | economic_relief
    priority: str  # critical | high | medium | low
    action: str
    condition: Callable[[RecommendationContext], bool]
    reason: Callable[[RecommendationContext], str]


def _pct_reason(ctx: RecommendationContext) -> str:
    return (
        f"{ctx.affected_population:,} people ({ctx.population_exposure_pct:.0f}% of the district's "
        f"{ctx.district_population:,} population) are projected to be affected."
    )


RULES_BY_DISASTER: Dict[str, List[RecommendationRule]] = {
    "flood": [
        RecommendationRule(
            "flood_evacuate_low_lying", "evacuation", "critical",
            "Evacuate Low-Lying and Riverbank Areas",
            lambda c: c.risk_at_least("high") or c.large_population_exposure,
            lambda c: f"Risk level is {c.risk_level} and {_pct_reason(c)}",
        ),
        RecommendationRule(
            "flood_deploy_pumps", "resource_deployment", "critical",
            "Deploy Pumps and Drainage Crews",
            lambda c: c.risk_at_least("high"),
            lambda c: f"Flood risk score is {c.risk_score:.0f}/100 ({c.risk_level}) -- active water removal is warranted.",
        ),
        RecommendationRule(
            "flood_shelters", "resource_deployment", "high",
            "Activate Emergency Shelters",
            lambda c: c.large_population_exposure,
            lambda c: f"{_pct_reason(c)} This exceeds the {LARGE_EXPOSURE_PCT_THRESHOLD:.0f}% / {LARGE_EXPOSURE_COUNT_THRESHOLD:,}-person threshold for organized sheltering.",
        ),
        RecommendationRule(
            "flood_close_roads", "infrastructure", "high",
            "Close Vulnerable Roads and Low Bridges",
            lambda c: c.moderate_infrastructure_risk,
            lambda c: f"Infrastructure risk is {c.infrastructure_risk:.0f}/100, above the {INFRA_RISK_MODERATE_THRESHOLD:.0f} threshold for proactive road closures.",
        ),
        RecommendationRule(
            "flood_inspect_embankments", "infrastructure", "high",
            "Inspect Embankments and Drainage Infrastructure",
            lambda c: c.high_infrastructure_risk,
            lambda c: f"Infrastructure risk is {c.infrastructure_risk:.0f}/100 -- above the {INFRA_RISK_HIGH_THRESHOLD:.0f} threshold for structural inspection, not just monitoring.",
        ),
        RecommendationRule(
            "flood_boats", "resource_deployment", "high",
            "Pre-position Boats and Search-and-Rescue Teams",
            lambda c: c.risk_level == "severe",
            lambda c: f"Risk level is severe (score {c.risk_score:.0f}/100) -- water-based rescue capability should be staged in advance.",
        ),
        RecommendationRule(
            "flood_public_alerts", "public_safety", "medium",
            "Issue Public Flood Alerts via SMS/Sirens",
            lambda c: c.risk_at_least("moderate"),
            lambda c: f"Flood risk is {c.risk_level} (score {c.risk_score:.0f}/100) -- public awareness reduces exposure even where evacuation isn't yet warranted.",
        ),
        RecommendationRule(
            "flood_monitor_gauges", "monitoring", "medium",
            "Monitor Upstream Reservoir and River Gauge Levels",
            lambda c: c.risk_at_least("moderate"),
            lambda c: f"Risk level ({c.risk_level}) warrants close tracking of upstream conditions before they translate into local impact.",
        ),
        RecommendationRule(
            "flood_relief_fund", "economic_relief", "medium",
            "Fast-Track Relief Fund and Insurance Claim Processing",
            lambda c: c.moderate_economic_impact,
            lambda c: f"Estimated economic loss is ${c.economic_loss_usd:,.0f}, above the ${ECONOMIC_LOSS_MODERATE_USD:,.0f} threshold for pre-positioning relief disbursement capacity.",
        ),
        RecommendationRule(
            "flood_routine", "monitoring", "low",
            "Continue Routine Monitoring; No Special Action Needed",
            lambda c: c.risk_level == "low",
            lambda c: f"Flood risk score is {c.risk_score:.0f}/100 (low) -- no elevated indicators at this time.",
        ),
    ],
    "cyclone": [
        RecommendationRule(
            "cyclone_mandatory_evacuation", "evacuation", "critical",
            "Issue Mandatory Coastal Evacuation Orders",
            lambda c: c.risk_level == "severe" or (c.risk_at_least("high") and c.large_population_exposure),
            lambda c: f"Risk level is {c.risk_level} and {_pct_reason(c)}",
        ),
        RecommendationRule(
            "cyclone_suspend_port", "resource_deployment", "critical",
            "Suspend Port, Fishing, and Coastal Transport Operations",
            lambda c: c.risk_level == "severe",
            lambda c: f"Cyclone risk is severe (score {c.risk_score:.0f}/100) -- vessels and port assets are directly threatened.",
        ),
        RecommendationRule(
            "cyclone_shelters", "resource_deployment", "high",
            "Activate Cyclone Shelters",
            lambda c: c.large_population_exposure,
            lambda c: f"{_pct_reason(c)} Above the large-scale sheltering threshold.",
        ),
        RecommendationRule(
            "cyclone_reinforce_infra", "infrastructure", "high",
            "Reinforce/Inspect Power Lines and Weak Structures",
            lambda c: c.moderate_infrastructure_risk,
            lambda c: f"Infrastructure risk is {c.infrastructure_risk:.0f}/100, above the {INFRA_RISK_MODERATE_THRESHOLD:.0f} threshold.",
        ),
        RecommendationRule(
            "cyclone_track_advisory", "public_safety", "medium",
            "Issue Cyclone Track Advisories Every 6 Hours",
            lambda c: c.risk_at_least("moderate"),
            lambda c: f"Cyclone risk is {c.risk_level} (score {c.risk_score:.0f}/100) -- frequent public updates are warranted.",
        ),
        RecommendationRule(
            "cyclone_relief_fund", "economic_relief", "medium",
            "Pre-Clear Insurance Claims Fast-Track Process",
            lambda c: c.moderate_economic_impact,
            lambda c: f"Estimated economic loss is ${c.economic_loss_usd:,.0f}, above the ${ECONOMIC_LOSS_MODERATE_USD:,.0f} threshold.",
        ),
        RecommendationRule(
            "cyclone_routine", "monitoring", "low",
            "Continue Routine Coastal Monitoring",
            lambda c: c.risk_level == "low",
            lambda c: f"Cyclone risk score is {c.risk_score:.0f}/100 (low).",
        ),
    ],
    "drought": [
        RecommendationRule(
            "drought_rationing", "resource_deployment", "critical",
            "Activate Water Rationing and Tanker Deployment",
            lambda c: c.risk_at_least("high"),
            lambda c: f"Drought risk is {c.risk_level} (score {c.risk_score:.0f}/100) -- prioritize drinking water over irrigation.",
        ),
        RecommendationRule(
            "drought_relief_fund", "economic_relief", "high",
            "Fast-Track Drought Relief Fund Disbursement to Farmers",
            lambda c: c.risk_level == "severe" or c.moderate_economic_impact,
            lambda c: f"Estimated economic loss is ${c.economic_loss_usd:,.0f}" + (
                " (severe risk level)." if c.risk_level == "severe" else f", above the ${ECONOMIC_LOSS_MODERATE_USD:,.0f} threshold."
            ),
        ),
        RecommendationRule(
            "drought_fodder_camps", "resource_deployment", "high",
            "Set Up Fodder Camps for Livestock",
            lambda c: c.moderate_population_exposure and c.risk_at_least("high"),
            lambda c: f"{_pct_reason(c)} Combined with {c.risk_level} drought risk, livestock feed supply is at risk.",
        ),
        RecommendationRule(
            "drought_conservation", "public_safety", "medium",
            "Issue Water Conservation Advisories",
            lambda c: c.risk_at_least("moderate"),
            lambda c: f"Drought risk is {c.risk_level} (score {c.risk_score:.0f}/100).",
        ),
        RecommendationRule(
            "drought_monitor", "monitoring", "medium",
            "Monitor Groundwater and Reservoir Levels",
            lambda c: c.risk_at_least("moderate"),
            lambda c: f"Risk level ({c.risk_level}) warrants close tracking of remaining water reserves.",
        ),
        RecommendationRule(
            "drought_resistant_crops", "infrastructure", "low",
            "Promote Drought-Resistant Cropping Patterns",
            lambda c: c.risk_at_least("high"),
            lambda c: f"Sustained {c.risk_level} drought risk (score {c.risk_score:.0f}/100) supports a longer-term cropping-pattern shift.",
        ),
        RecommendationRule(
            "drought_routine", "monitoring", "low",
            "Continue Routine Agricultural Advisories",
            lambda c: c.risk_level == "low",
            lambda c: f"Drought risk score is {c.risk_score:.0f}/100 (low).",
        ),
    ],
    "heatwave": [
        RecommendationRule(
            "heatwave_cooling_centers", "resource_deployment", "critical",
            "Declare Heatwave Emergency; Open Public Cooling Centers",
            lambda c: c.risk_level == "severe",
            lambda c: f"Heatwave risk is severe (score {c.risk_score:.0f}/100).",
        ),
        RecommendationRule(
            "heatwave_hospital_alert", "resource_deployment", "critical",
            "Alert Hospitals to Prepare for Heat-Illness Admissions",
            lambda c: c.risk_at_least("high"),
            lambda c: f"Heatwave risk is {c.risk_level} (score {c.risk_score:.0f}/100) -- healthcare surge capacity should be ready.",
        ),
        RecommendationRule(
            "heatwave_restrict_hours", "public_safety", "high",
            "Restrict Outdoor Labor/School Hours During Peak Afternoon Heat",
            lambda c: c.risk_at_least("high") and c.moderate_population_exposure,
            lambda c: f"{_pct_reason(c)} Combined with {c.risk_level} heatwave risk, outdoor exposure during peak hours is unsafe.",
        ),
        RecommendationRule(
            "heatwave_grid_inspection", "infrastructure", "high",
            "Inspect Power Grid for Heat-Load Stress",
            lambda c: c.moderate_infrastructure_risk,
            lambda c: f"Infrastructure risk is {c.infrastructure_risk:.0f}/100 -- elevated AC/cooling load raises grid failure risk.",
        ),
        RecommendationRule(
            "heatwave_advisory", "public_safety", "medium",
            "Issue Public Heat Advisory with Hydration Guidance",
            lambda c: c.risk_at_least("moderate"),
            lambda c: f"Heatwave risk is {c.risk_level} (score {c.risk_score:.0f}/100).",
        ),
        RecommendationRule(
            "heatwave_routine", "monitoring", "low",
            "Continue Routine Seasonal Monitoring",
            lambda c: c.risk_level == "low",
            lambda c: f"Heatwave risk score is {c.risk_score:.0f}/100 (low).",
        ),
    ],
    "aqi": [
        RecommendationRule(
            "aqi_health_advisory", "public_safety", "critical",
            "Issue Public Health Advisory for Hazardous Air Quality",
            lambda c: c.risk_at_least("high"),
            lambda c: f"Air quality risk is {c.risk_level} (score {c.risk_score:.0f}/100).",
        ),
        RecommendationRule(
            "aqi_restrict_outdoor", "public_safety", "high",
            "Restrict Outdoor Activity for Sensitive Groups",
            lambda c: c.risk_at_least("moderate"),
            lambda c: f"Air quality risk is {c.risk_level} (score {c.risk_score:.0f}/100) -- children, elderly, and respiratory patients are at elevated risk.",
        ),
        RecommendationRule(
            "aqi_mask_distribution", "resource_deployment", "high",
            "Distribute N95 Masks in Affected Wards",
            lambda c: c.large_population_exposure,
            lambda c: f"{_pct_reason(c)} exceeds the large-scale distribution threshold.",
        ),
        RecommendationRule(
            "aqi_industrial_curbs", "infrastructure", "medium",
            "Enforce Temporary Industrial Emission Curbs",
            lambda c: c.moderate_infrastructure_risk,
            lambda c: f"Infrastructure/emission-source risk proxy is {c.infrastructure_risk:.0f}/100.",
        ),
        RecommendationRule(
            "aqi_routine", "monitoring", "low",
            "Continue Routine Air Quality Monitoring",
            lambda c: c.risk_level == "low",
            lambda c: f"AQI risk score is {c.risk_score:.0f}/100 (low).",
        ),
    ],
}


def generate_recommendations(ctx: RecommendationContext, limit: int = 8) -> List[Dict[str, Any]]:
    """
    Evaluates every candidate rule for this disaster type against the real
    prediction context and returns only the ones that fired, ordered by
    priority (critical first). This is the single entry point every service
    in this app calls -- DisasterService, SimulationEngine -- so a rule
    change here is reflected everywhere at once.
    """
    rules = RULES_BY_DISASTER.get(ctx.disaster_type, [])
    fired = [rule for rule in rules if rule.condition(ctx)]
    fired.sort(key=lambda r: PRIORITY_ORDER.get(r.priority, 99))

    results = [
        {
            "id": rule.id,
            "action": rule.action,
            "category": rule.category,
            "priority": rule.priority,
            "reason": rule.reason(ctx),
        }
        for rule in fired[:limit]
    ]
    return results
