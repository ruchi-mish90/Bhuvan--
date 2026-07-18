# BHUVAN-∞ — AI-Powered Climate Intelligence Digital Twin for India

> A full-stack platform that ingests real climate/air-quality/satellite data for Indian districts, trains machine learning models on that data to forecast flood, cyclone, drought, heatwave, and air-quality risk, explains every prediction in plain language, and lets users run manual what-if disaster scenarios — all built with a deliberate, code-enforced policy: **no fabricated numbers, ever.** Where real data doesn't exist, the platform shows that honestly instead of inventing a value.

---

## Table of Contents

1. [Vision & Problem Statement](#1-vision--problem-statement)
2. [Feature Overview](#2-feature-overview)
3. [System Architecture](#3-system-architecture)
4. [Data Pipeline](#4-data-pipeline)
5. [Machine Learning](#5-machine-learning)
6. [Simulation Lab vs. AI Prediction](#6-simulation-lab-vs-ai-prediction)
7. [Formulas Reference](#7-formulas-reference)
8. [Explainable AI](#8-explainable-ai)
9. [GIS & Mapping](#9-gis--mapping)
10. [Backend Architecture](#10-backend-architecture)
11. [Frontend Architecture](#11-frontend-architecture)
12. [Database Schema](#12-database-schema)
13. [API Reference](#13-api-reference)
14. [Authentication & Security](#14-authentication--security)
15. [Performance](#15-performance)
16. [Deployment](#16-deployment)
17. [Limitations](#17-limitations-read-this-before-a-live-demo)
18. [Future Roadmap](#18-future-roadmap)

---

## 1. Vision & Problem Statement

**The problem:** India spans one of the world's most climate-hazard-diverse geographies — Himalayan cold deserts, monsoon floodplains, cyclone-exposed coastlines, and drought-prone interior plains, all in one country. Climate risk information for this exists, but it's fragmented across NASA, ISRO, CPCB, and state disaster-management portals, rarely combined, rarely explained, and almost never actionable at the district level in real time.

**The mission:** give district administrators, disaster-management planners, researchers, and citizens one place to see — for any of India's districts — real recent weather and air quality, a machine-learning-derived risk forecast for the five hazards that matter most (flood, cyclone, drought, heatwave, poor air quality), *why* the model thinks what it thinks, and a tool to stress-test "what if this got worse" scenarios for planning purposes.

**Why this matters for India specifically:** climate disasters disproportionately hit exactly the populations with the least capacity to absorb the shock — and disaster response is fastest and most effective when it's district-specific and available *before* the event, not reconstructed after. A platform that turns raw satellite/weather data into an explainable, district-level early-warning signal is directly useful to India's disaster-management ecosystem.

**Target users:** district disaster-management officers, state climate/agriculture departments, researchers, NGOs doing climate-vulnerability work, and citizens who want to understand their own district's risk profile.

**Project goals:**
- Ingest real, verifiable climate/air-quality/satellite data — never simulate raw inputs.
- Train explainable ML models on that real data, not black-box predictions.
- Make every number traceable to a data source, a validated model, or a documented, cited assumption.
- Provide a genuine what-if scenario tool for planning, clearly separated from the real forecast.
- Be honest in the UI when data doesn't exist for a given district/date, rather than presenting a fabricated value.

---

## 2. Feature Overview

| Feature | Purpose |
|---|---|
| **Interactive Digital Twin** | 3D globe (Cesium) + timeline scrubber showing India's districts and their real climate state, including historical playback bounded by actual backfilled data |
| **Climate Monitor** | Per-district temperature, rainfall, and air-quality trends over the last 30 days, sourced from real ingested readings |
| **District Dashboard** | At-a-glance overview: national metrics, active alerts, top-risk districts |
| **AI Disaster Prediction** | ML-forecasted risk for flood, cyclone, drought, heatwave per district, with confidence and explanation |
| **Simulation Lab** | Manual what-if scenario tool — user-set intensity/duration, real data as the baseline, transparent exposure/economic assumptions |
| **Manual Scenario Builder** | Direct parameter sliders (rainfall, temperature, river level, population density, humidity) for building a custom quick-flood scenario |
| **Explainable AI (XAI)** | Every prediction ships with feature importances, a plain-language "why," and an honestly-reported confidence score |
| **Risk Analytics** | Aggregated risk-level breakdowns across districts and hazard types |
| **Historical Climate Analysis** | Rainfall/temperature/AQI history charts per district |
| **AQI Monitoring** | Real-time air quality from OpenAQ ground stations, converted from PM2.5 to a US-EPA-style AQI |
| **Weather Monitoring** | Temperature, humidity, precipitation, wind, solar radiation from NASA POWER |
| **GIS Mapping** | Mapbox interactive map (with a schematic fallback if no token is configured) + Cesium 3D globe |
| **Heatmaps** | District anomaly heatmap colored by real current climate-health score |
| **Risk Polygons** | Simulation Lab's affected-radius circle, explicitly labeled as a model-derived estimate, never confused with a real administrative boundary |
| **Timeline Analysis** | Data-backed "as of" historical scrubber, bounded by real backfilled date range |
| **District Health** | A composite health score per district derived from real recent climate readings |
| **Multi-Hazard Prediction** | One shared ML pipeline across all 5 hazard/metric targets |
| **AI Assistant (Chat)** | Conversational Q&A grounded in this platform's own real district data |
| **API** | Full FastAPI backend, versioned under `/api`, documented in section 13 |
| **Authentication** | Supabase JWT-based auth (see section 14) |
| **Background Jobs** | Celery + Redis for scheduled ingestion, alert generation, forecast refresh, report generation |
| **Logging** | Structured logging via `loguru` throughout every pipeline step |
| **Error Handling** | Every external API call (NASA, OpenAQ, Bhuvan) fails gracefully — degrades to "no data," never a fabricated value |
| **Deployment Support** | Docker Compose for API + Redis + Celery worker + beat scheduler |

---

## 3. System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend (React 19 + TypeScript + Vite)"]
        UI[Pages: Dashboard, Digital Twin,<br/>Climate Monitor, Simulation Lab,<br/>Disaster Prediction, AI Assistant]
        Map[Mapbox GL / Cesium Globe]
        Charts[Recharts]
    end

    subgraph API["Backend (FastAPI, async)"]
        Routers[API Routers<br/>/api/*]
        Services[Service Layer<br/>business logic]
        Repos[Repository Layer<br/>SQLAlchemy async]
        ML[ML Layer<br/>scikit-learn models]
        Pipeline[Ingestion Pipeline<br/>Fetch→Validate→Clean→<br/>Transform→Aggregate→Store]
    end

    subgraph Workers["Celery Workers + Beat"]
        Ingest[Daily NASA POWER ingestion]
        Alerts[Hourly alert generation]
        Forecasts[6-hourly forecast refresh]
        Reports[Async PDF report generation]
    end

    subgraph External["External Data Sources"]
        NASA[NASA POWER<br/>weather, live]
        GIBS[NASA GIBS<br/>satellite tiles, live]
        FIRMS[NASA FIRMS<br/>fire detection, live]
        OpenAQ[OpenAQ<br/>air quality, live]
        Bhuvan[ISRO Bhuvan<br/>MOCK MODE — pending access]
        OSM[OpenStreetMap Overpass<br/>infrastructure, live]
    end

    subgraph Data["Data Layer"]
        PG[(Supabase Postgres)]
        Redis[(Redis<br/>broker + result backend)]
        Storage[(Supabase Storage<br/>report PDFs)]
    end

    UI --> Routers
    Map --> Routers
    Charts --> Routers
    Routers --> Services
    Services --> Repos
    Services --> ML
    Repos --> PG
    Pipeline --> NASA
    Pipeline --> OpenAQ
    Pipeline --> PG
    Services --> Bhuvan
    Services --> OSM
    Services --> GIBS
    Services --> FIRMS
    Workers --> Pipeline
    Workers --> Redis
    Services --> Storage
```

---

## 4. Data Pipeline

```mermaid
flowchart LR
    A[NASA POWER API<br/>daily weather] --> B[Fetch]
    B --> C[Validate<br/>range checks per field]
    C --> D[Clean<br/>interpolate gaps,<br/>clip outliers]
    D --> E[Transform<br/>derived features:<br/>heat index, rolling sums]
    E --> F[Aggregate<br/>district-daily rollup]
    F --> G[(climate_data table)]
    H[OpenAQ API<br/>PM2.5] --> I[Nearest station lookup<br/>+ EPA AQI conversion]
    I --> G
    G --> J[ML Training<br/>pooled across districts]
    J --> K[Prediction + Explanation]
    K --> L[API Response]
    L --> M[Frontend Visualization]
```

**Ingestion is real, not simulated:** `backend/app/pipeline/orchestrator.py` calls the live NASA POWER API for every district, validates each field against realistic physical ranges (`pipeline/validation.py`), interpolates only small (≤3 day) gaps, clips statistical outliers against a rolling median, then writes to Postgres. AQI is fetched from OpenAQ's nearest reporting station within 25km and converted from PM2.5 using the real US EPA breakpoint table (`integrations/openaq/client.py`) — if no station exists nearby, `air_quality_index` is left `NULL`, never defaulted to a fake value.

---

## 5. Machine Learning

### Model: `GradientBoostingRegressor` (scikit-learn)

One model type is used throughout the platform — trained as **5 independent instances**, one per prediction target:

| Target | Metric predicted | Extra covariates | Notes |
|---|---|---|---|
| Flood | `precipitation_mm` | humidity | |
| Cyclone | `wind_speed_ms` | humidity | + coastal-proximity feature (real haversine distance to India's coastline) |
| Drought | `precipitation_mm` | humidity, temperature | same metric as flood, inverted risk direction |
| Heatwave | `temperature_max_c` | humidity, solar radiation, wind | |
| AQI | `air_quality_index` | humidity, wind, temperature | |

**Why GradientBoostingRegressor:** the platform's real data volume per district is realistically hundreds to low-thousands of daily rows — not enough to justify a deep learning model, and gradient boosting handles nonlinear seasonal/lag relationships well while providing built-in, genuine feature importances for free (needed for the Explainable AI layer). It's a standard, defensible, well-understood choice for tabular time-series regression at this scale.

**Hyperparameters** (identical across all 5 targets): `n_estimators=150, max_depth=3, learning_rate=0.08, random_state=42`.

### Feature Engineering (`app/ml/features.py`)
- `sin_doy`, `cos_doy` — cyclical day-of-year encoding, `sin(2π·dayofyear/365.25)` / `cos(...)`, so the model learns seasonality without a hard Jan-1 discontinuity
- `roll_mean_7`, `roll_mean_14` — 7/14-day rolling means of the target metric, per district
- `lag_1` — previous day's reading
- Disaster-specific 7-day rolling means of extra covariates (humidity, temperature, wind, solar radiation as applicable)
- `coastal_proximity_score` (cyclone only) — real geometric calculation against ~27 reference points tracing India's coastline

### Training Pipeline
1. Pool every district's historical `climate_data` rows together (a single district rarely has enough rows alone).
2. Build a supervised frame: features at day T → target metric value at day T + horizon.
3. **Time-based 80/20 holdout split** (not random) — validates on the most recent slice, the honest measure of forecasting skill.
4. Fit `GradientBoostingRegressor` on the training split.
5. Compute validation MAE and R² on the held-out slice (only if ≥5 holdout rows exist — otherwise honestly reported as `null`, never a fabricated metric).
6. Extract `feature_importances_` directly from the fitted model.

### Model Caching & Auto-Retraining
Trained models are persisted to disk (`joblib`) with metadata (`.meta.json`) including training timestamp, sample count, and validation metrics. A cached model is reused if it's less than **6 hours old**; otherwise it's automatically retrained on the next request.

### Historical Fallback
If fewer than **30 pooled training rows** exist for a target (e.g. right after a fresh deployment), no model is fit at all — the system falls back to the district's own historical mean, and reports `sufficient_data: false` honestly in the API response rather than fitting a model that would just memorize noise.

### Prediction Workflow
```
get_or_train() → predict_metric() → explain_prediction()
```
Every call site (`disaster_service.py`, `aqi_service.py`, `simulation_engine.py`) funnels through these same three functions in `ml/risk_models.py` — one shared, consistent prediction path across the whole platform.

### Validation Approach
Time-based holdout (not k-fold, not random split) — appropriate for forecasting, since a random split would let the model "see the future" during training via interleaved rows.

### Limitations (stated honestly, not hidden)
- Training data volume varies significantly by district — some have hundreds of rows, others (freshly seeded or rarely ingested) have only a handful.
- `missing_signals` per hazard (e.g. flood is missing river-gauge level, elevation, land-cover class; drought is missing NDVI and soil moisture) are explicitly documented in every API response's `model_metadata`, not glossed over.
- This predicts a statistical metric value and converts it to a risk percentile — it is **not** a physically-modeled hydrological or atmospheric simulation.

---

## 6. Simulation Lab vs. AI Prediction

These are two distinct features and are not the same thing:

| | **AI Prediction** (Disaster Prediction page) | **Simulation Lab** |
|---|---|---|
| Purpose | Estimate the most likely real future risk | Let a user stress-test a hypothetical "what if" |
| Data | Real historical + live data only | Same real data as the baseline, then a user-chosen intensity multiplier on top |
| User input | None — fully automatic | Intensity slider (0–1) + duration |
| Output framing | "This is our best real forecast" | "Here's what your scenario suggests, compared to the model's own baseline" |
| Model | Same `GradientBoostingRegressor` per hazard | Same trained models — Simulation Lab does not retrain or use a different model |

**How the Simulation Lab actually works:**
1. Runs the exact same trained ML model as AI Prediction to get a real, data-driven baseline projection for the chosen district/hazard.
2. Converts that projection to a risk score via historical percentile (see formulas below).
3. Applies the user's intensity slider as a documented multiplier: `0.5 + intensity` → ranges 0.5x–1.5x. At `intensity = 0.5`, the scenario equals the model's own untouched baseline.
4. Recomputes population exposure, economic loss, confidence, and an affected-radius GIS polygon from the adjusted risk score.
5. Returns both the baseline and the user's scenario side by side (`scenario_comparison` in the API response), so the UI can show a genuine before/after comparison.

The **Manual Scenario Builder** (a "quick flood" variant) works the same way but lets the user directly set rainfall, river level, temperature, humidity, and population density rather than a single intensity slider.

---

## 7. Formulas Reference

*All formulas below are implemented in `backend/app/services/simulation_engine.py`, `backend/app/services/impact_estimation.py`, and `backend/app/ml/features.py`. These are scenario-estimation formulas intended for planning and decision-support use, not official government damage assessments.*

### Historical Percentile → Risk Score
```
percentile = % of all historical readings (pooled across districts) that are less than the projected value
risk_score = percentile                    # flood, cyclone, heatwave, AQI: higher value = higher risk
risk_score = 100 - percentile              # drought only: lower rainfall percentile = higher risk
```

### Scenario Intensity Adjustment
```
scenario_multiplier = 0.5 + intensity        # intensity ∈ [0, 1] → multiplier ∈ [0.5, 1.5]
scenario_risk_score = clamp(baseline_risk_score × scenario_multiplier, 0, 100)
```

### Risk Level Bucketing
```
score ≥ 75 → Severe
score ≥ 50 → High
score ≥ 25 → Moderate
score < 25 → Low
```

### Confidence Score
```
model_confidence      = clamp((R² + 1) / 2, 0, 1)     [or 0.55 if trained-but-unvalidated, 0.35 if no model fit]
data_volume_confidence = clamp(log10(n_samples + 1) / 3, 0, 1)
scenario_confidence    = 1 - |scenario_risk_score - baseline_risk_score| / 100

confidence_pct = clamp(0.5 × model_confidence + 0.25 × data_volume_confidence + 0.25 × scenario_confidence, 0.05, 0.95) × 100
```
Never claims 0% or 100% confidence. Weighted toward real model validation quality (50%), with data volume and scenario-deviation-from-baseline each contributing 25%.

### Population Exposure
```
exposure_fraction   = EXPOSURE_FRACTION_AT_MAX_RISK[hazard] × (risk_score / 100)
affected_population = round(district.population × exposure_fraction)
```
`EXPOSURE_FRACTION_AT_MAX_RISK` is a documented planning heuristic (not a per-district measured statistic): flood 0.50, cyclone 0.40, drought 0.70, heatwave 0.80, AQI 0.90.

### Economic Loss
```
estimated_loss_per_person = ASSUMED_ECONOMIC_LOSS_PER_AFFECTED_PERSON_USD[hazard]
estimated_economic_loss   = round(affected_population × estimated_loss_per_person)
```
`estimated_loss_per_person` for **flood is directly sourced**: **$180.53**, computed from Hussain et al. 2012, *"Human impact and financial loss of floods in Southeast Asia, 2007–2011"* (CRED/EM-DAT database) — $4.671B total economic loss ÷ 25,873,228 people affected across 42 floods in 6 countries. The other three hazards (cyclone ×1.3, drought ×0.4, heatwave ×0.25) are that flood anchor scaled by relative severity ratios from Pal & Ghosh 2022, *"Role of income and government responsiveness in reducing the death toll from floods in Indian states"* (Nature Scientific Reports) — explicitly labeled in code as **extrapolated, not independently measured**.

### Uncertainty Band
```
band = max(0.1, (100 - confidence_pct) / 100 × 0.6)
range = [value × (1 - band), value × (1 + band)]
```
Applied to both the population and economic-loss estimates — lower confidence produces a visibly wider range, never a false-precision single number.

### Impact (Affected) Radius
```
affected_radius_km = √(exposure_fraction × district.area_sq_km / π)
```
The area of a circle covering the exposed-fraction share of the district's total area, back-solved for radius.

### Circular GIS Polygon Generation
A 48-point polygon approximating a circle of `affected_radius_km` around the district's centroid:
```
for i in 0..48:
    angle = 2π × i / 48
    Δlat  = (radius_km / 111.0) × sin(angle)
    Δlon  = (radius_km / (111.0 × cos(lat))) × cos(angle)
    point = [longitude + Δlon, latitude + Δlat]
```
Explicitly labeled in the resulting GeoJSON (`"note": "Model-derived estimate, not an official boundary"`) — never rendered indistinguishably from the district's real administrative boundary.

---

## 8. Explainable AI

Every prediction across the platform ships with:

- **Feature importance** — pulled directly from the fitted model's `feature_importances_` (real learned weights, not a generic/fabricated explanation), mapped to human-readable labels ("recent 7-day rolling average," "seasonal timing," "coastal proximity," etc.) and ranked descending.
- **Local prediction explanation** — a per-prediction decomposition (`app/ml/explain.py`) answering "why did *this specific district, today* score this," distinct from the model's global average importance.
- **Confidence score** — see formula above; always reported alongside the honest reasoning behind it (validation R², sample count, and how far a scenario deviates from the data-driven baseline).
- **How to interpret a prediction:** a risk score is a statistical projection from real historical + recent climate data, not a guarantee of future conditions. Confidence reflects model validation quality and data volume, not certainty. `missing_signals` lists real-world data this deployment doesn't currently ingest (e.g. river-gauge level for flood), so a user knows exactly what the model *isn't* seeing.

---

## 9. GIS & Mapping

- **Interactive 2D map:** Mapbox GL, `frontend/src/components/widgets/IndiaMap.tsx`. Falls back to a schematic radar-style projection if no `VITE_MAPBOX_TOKEN` is configured — no crash, no setup required, but the fallback should be verified against your actual demo environment before presenting.
- **3D Digital Twin globe:** Cesium (via `resium`), `frontend/src/pages/DigitalTwin.tsx`. Falls back to a bundled offline Natural Earth texture if no `VITE_CESIUM_ION_TOKEN` is set.
- **District visualization:** every district is plotted at its real seeded lat/lon centroid.
- **Risk polygons:** the Simulation Lab's affected-radius circle (see Formulas section) — always rendered as a distinct GeoJSON feature (`kind: estimated_affected_radius`) from any real boundary data.
- **Real administrative boundaries:** fetched from `udit-001/india-maps-data` (community-curated, CC BY 4.0) when available for a district — clearly labeled with its source in the GeoJSON response, and the response also reports `real_boundary_available: false` honestly when it isn't.
- **Satellite layers:** real, live NASA GIBS WMTS tiles (MODIS Terra true-color, VIIRS true-color, land surface temperature, active fire/thermal anomalies) — no API key required, genuinely public.
- **Nearby infrastructure:** real hospitals, shelters, roads, and rivers from the OpenStreetMap Overpass API — empty categories mean OSM has no mapped features there, never a fabricated fallback list.
- **Timeline / spatial-temporal analysis:** the Climate Monitor and Digital Twin timeline scrubbers both query `/climate/as-of?on_date=...`, bounded by the real earliest/latest date actually present in `climate_data` (via `/climate/data-range`) — not a decorative, unconnected slider.

---

## 10. Backend Architecture

**Stack:** FastAPI (async), SQLAlchemy 2.0 (async ORM), PostgreSQL (via Supabase), Alembic migrations, Celery + Redis for background jobs, scikit-learn for ML, `loguru` for logging.

**Layering (strict, one-directional dependency flow):**
```
API routers (app/api/*)
    → Services (app/services/*)          — business logic, orchestration
        → Repositories (app/repositories/*)  — SQLAlchemy queries, one per model
            → Models (app/models/*)          — ORM table definitions
        → ML layer (app/ml/*)             — model training/prediction/explanation
        → Integrations (app/integrations/*)  — external API clients (NASA, OpenAQ, Bhuvan, OSM)
```
This keeps routers thin (HTTP concerns only), services holding all real logic, and repositories the *only* place raw SQLAlchemy queries are written — a consistent pattern across every one of the ~14 domain areas in the codebase.

**Ingestion Pipeline** (`app/pipeline/`): a distinct Fetch → Validate → Clean → Transform → Aggregate → Store pipeline used by the full backfill path (`scripts/backfill_climate.py`), separate from the lighter-weight incremental path (`ClimateService.ingest_district_from_nasa_power`) used by the scheduled Celery task — both converge on the same `climate_data` table and both correctly attach AQI only to the most recent day per run.

**Background Jobs (Celery + Redis):**
| Task | Schedule |
|---|---|
| `ingest_all_districts_climate` | Daily at 02:00 |
| `generate_alerts_from_forecasts` | Hourly |
| `refresh_all_forecasts` | Every 6 hours |
| Report generation (PDF) | On-demand, async (202 Accepted + poll pattern) |

**Logging:** every pipeline stage, external API call (request + response), database write, and error path logs through `app.core.logging.app_logger` (loguru) — verified in this codebase down to individual `[AQI]`/`[DB]` tagged log lines for the ingestion pipeline specifically.

**Caching:** **not currently implemented.** Redis is running (for Celery) but is not used as a response cache for read-heavy endpoints like `/climate/current` or `/dashboard/overview`. Documented honestly here rather than left undocumented — see [Limitations](#17-limitations-read-this-before-a-live-demo).

**Error Handling:** every external integration client (NASA POWER, OpenAQ, ISRO Bhuvan, OSM Overpass) wraps calls in retry logic (`tenacity`, exponential backoff, 3 attempts) and degrades to `None`/empty-list on final failure — errors are logged with the real underlying cause, never silently swallowed, and never masked by a fabricated fallback value.

---

## 11. Frontend Architecture

**Stack:** React 19, TypeScript, Vite, Tailwind CSS, TanStack React Query (data fetching/caching), Recharts (charts), Mapbox GL + `react-leaflet` (2D maps), Cesium + `resium` (3D globe), `@react-three/fiber` + `@react-three/drei` (rotating 3D Earth on the landing page), Framer Motion (animation), Supabase JS client (auth).

**Structure:**
```
frontend/src/
  components/
    layout/     Sidebar, Navbar, NotificationPanel, AppLayout
    ui/         GlassCard, Badge, Button, StatCard, Skeleton, ErrorState
    charts/     AnomalyChart, RiskBarChart (Recharts)
    widgets/    DistrictHeatmap, IndiaMap (Mapbox + schematic fallback)
    three/      IndiaEarth (rotating 3D globe)
  pages/        Landing, Dashboard, DigitalTwin, ClimateMonitor, DisasterPrediction,
                SimulationLab, SatelliteExplorer, AiAssistant, Reports, Settings
  hooks/        useClimate, useDistricts, useDistrictHealth, useNotificationsSocket, ...
  types/        Shared TypeScript interfaces
  lib/          Utilities (cn, severity color maps, formatters)
```

**Design language:** a dark-mode-only "mission control" HUD aesthetic — glass panels with viewfinder corner brackets, monospace data readouts, a consistent signal-color severity scale across every widget.

**Responsive design:** Tailwind's responsive utility classes throughout; verified functional at both desktop and the ~380px mobile breakpoint.

**Real-time features:** live WebSocket connection (`useNotificationsSocket`) for push notifications; TanStack Query for automatic background refetching on data pages.

---

## 12. Database Schema

PostgreSQL (Supabase), UUID primary keys throughout (`gen_random_uuid()`), full Row Level Security policies on user-owned tables.

| Table | Purpose | Key relationships |
|---|---|---|
| `districts` | Reference data: 30 seeded Indian districts (name, state, code, lat/lon, population, area) | Referenced by nearly every other table |
| `users` / `profiles` | Mirrors Supabase `auth.users`; `profiles` holds app-specific preferences | `profiles.user_id → users.id` |
| `climate_data` | Daily weather + AQI readings per district (temperature, humidity, precipitation, wind, solar radiation, AQI) | `district_id → districts.id`, unique on `(district_id, record_date)` |
| `satellite_data` | Satellite image/layer metadata per district/date | `district_id → districts.id` |
| `forecast_data` | ML-generated risk forecasts (disaster type, risk score/level, probability, confidence) | `district_id → districts.id` |
| `alerts` | Active/resolved/expired alerts generated from forecasts | `district_id → districts.id` |
| `simulations` | Simulation Lab run history (parameters, status, result JSON) | `user_id → users.id`, `district_id → districts.id` |
| `reports` | Generated PDF report metadata + storage URL | `user_id → users.id`, `district_id → districts.id` |
| `chat_history` | AI Assistant conversation log | `user_id → users.id`, optional `context_district_id → districts.id` |
| `notifications` | Per-user notification feed | `user_id → users.id` |
| `system_logs` | Structured application log table *(schema present; not currently written to by the reviewed code path — see Limitations)* | none |

**Indexes:** composite index on `climate_data(district_id, record_date)` for the very common "history for district X in date range" query pattern; individual indexes on every foreign key; `districts(state, name)` composite for search/filter.

**Row Level Security:** `profiles`, `simulations`, `reports`, `chat_history`, `notifications` are all RLS-protected (`auth.uid() = user_id`) so a user can only read/write their own rows if querying Supabase directly with their own JWT. Reference/monitoring tables (`districts`, `climate_data`, `satellite_data`, `forecast_data`, `alerts`, `system_logs`) are intentionally not user-owned data and stay RLS-open for reads, with all writes going through the service-role-authenticated backend.

---

## 13. API Reference

Base path: `{API_V1_PREFIX}` (default `/api`). Full interactive docs auto-generated by FastAPI at `/docs` when running locally.

| Router | Method | Path | Purpose |
|---|---|---|---|
| Districts | GET | `/districts` | List all districts |
| Districts | GET | `/districts/{id}` | Single district detail |
| Climate | GET | `/climate/data-range` | Real min/max date actually backfilled |
| Climate | GET | `/climate/current` | Latest reading per district (live) |
| Climate | GET | `/climate/as-of` | Historical snapshot as of a given date |
| Climate | GET | `/climate/history` | Time-series history for one district |
| Climate | GET | `/climate/trends` | Aggregated trend summary |
| Dashboard | GET | `/dashboard/overview` | National overview metrics |
| Dashboard | GET | `/dashboard/metrics` | Key stat cards |
| Dashboard | GET | `/dashboard/alerts` | Active alerts feed |
| Disaster | GET | `/disaster/flood` | Flood risk overview, all districts |
| Disaster | GET | `/disaster/cyclone` | Cyclone risk overview |
| Disaster | GET | `/disaster/drought` | Drought risk overview |
| Disaster | GET | `/disaster/heatwave` | Heatwave risk overview |
| AQI | GET | `/aqi` | National AQI overview |
| AQI | GET | `/aqi/{district_id}` | Per-district AQI forecast |
| District Health | GET | `/district-health` | Health score, all districts |
| District Health | GET | `/district-health/{id}` | Health score detail, one district |
| Historical Trends | GET | `/historical-trends/{district_id}` | Long-range historical analysis |
| Simulation | POST | `/simulation/quick-flood` | Manual Scenario Builder |
| Simulation | POST | `/simulation/run` | Full Simulation Lab run (async, 202) |
| Simulation | GET | `/simulation/{id}` | Poll simulation result |
| Satellite | GET | `/satellite/images` | Satellite image metadata |
| Satellite | GET | `/satellite/layers` | Available GIBS layers |
| Satellite | GET | `/satellite/history` | Historical satellite imagery |
| Reports | GET | `/reports` | List generated reports |
| Reports | POST | `/reports/generate` | Trigger report generation (async, 202) |
| Reports | GET | `/reports/download/{id}` | Download a generated report |
| Chat | POST | `/chat` | Send a message to the AI Assistant |
| Chat | GET | `/chat/history` | Conversation history |
| Notifications | GET | `/notifications` | User notification feed |
| Admin *(requires `X-Admin-Key`)* | POST | `/admin/ingest-climate` | Manually trigger climate ingestion |
| Admin | POST | `/admin/refresh-forecasts` | Manually trigger forecast refresh |
| Admin | GET | `/admin/health-check` | System health incl. AQI/model status |
| WebSocket | — | `/ws/notifications` | Live notification push |

---

## 14. Authentication & Security

- **Authentication:** Supabase Auth. The frontend signs users in via `supabase-js`; the backend independently verifies the resulting JWT (`app/core/security.py`) — HS256, signed with `SUPABASE_JWT_SECRET`, audience-checked — on every authenticated route via a FastAPI dependency. No custom password handling anywhere in this codebase.
- **Admin routes:** a separate, simpler shared-secret scheme (`X-Admin-Key` header) protects `/admin/*` — appropriate for a hackathon-scoped deployment; a production system would use short-lived scoped tokens instead.
- **CORS:** explicit allowed-origins list (`CORS_ORIGINS` env var), not a wildcard.
- **Secrets:** all credentials load from environment variables (`.env`, gitignored); `.env.example` ships with safe placeholder values only — verified to contain zero real keys.
- **Row Level Security:** see Database Schema section — enforced at the Postgres level, not just the application level, for user-owned tables.
- **Known gap (documented honestly):** no request rate limiting is currently implemented anywhere in the API. See Limitations.

---

## 15. Performance

- **Async throughout the backend:** every route handler, service method, and repository query is `async`/`await` (SQLAlchemy async engine, `httpx.AsyncClient` for all external calls) — the backend does not block on I/O.
- **Background jobs offloaded to Celery:** slow operations (bulk ingestion, PDF report generation) never run inline in a request/response cycle; the API returns `202 Accepted` and the client polls for the result.
- **Model caching:** trained ML models are cached to disk and reused for up to 6 hours rather than retrained on every request.
- **Known gaps (documented honestly):**
  - No response caching layer on read-heavy endpoints (Redis is available but unused for this).
  - AQI ingestion makes one sequential external HTTP call per district per pipeline run.
  - The frontend currently ships as a single ~9MB JS bundle (no route-level code splitting yet) — the Digital Twin's Cesium dependency is the largest contributor.

---

## 16. Deployment

**Local development:**
```bash
# Backend
cd backend
pip install -r requirements.txt
alembic upgrade head
# then in Supabase SQL editor, run scripts/supabase_rls.sql and
# scripts/supabase_auth_trigger.sql
python scripts/seed_districts.py
uvicorn app.main:app --reload   # http://localhost:8000

# Frontend (separate terminal)
cd frontend
npm install
npm run dev                     # http://localhost:5173
```

**Docker Compose** (from `backend/`): `docker compose up --build` runs the API, Redis, Celery worker, and Celery beat scheduler together. A separate `docker-compose.prod.yml` exists for production-oriented configuration.

**Environment variables:** every required and optional variable is documented with a safe placeholder in `backend/.env.example` and `frontend/.env.example`, including where to obtain each key (Supabase Dashboard, NASA Earthdata, OpenAQ, Mapbox, Cesium Ion, Anthropic).

**Database migrations:** Alembic, single consolidated initial migration (`alembic/versions/0001_initial_schema.py`) matching the live schema exactly. As an alternative to running Alembic locally, `supabase_setup.sql` (project root) contains the same schema as one script pasteable directly into the Supabase SQL Editor — useful if you'd rather not run Python locally just to provision the database. `final_production_supabase.sql` (project root) is a further-consolidated single-paste version that also bundles the RLS policies, the auth-sync trigger, and the `climate-reports` storage bucket creation in one file.

**CI/CD:** two GitHub Actions workflows, path-scoped so each only runs when its half of the repo changes:
- `.github/workflows/backend-ci.yml` — `ruff` lint → `pytest` (against real ephemeral Postgres + Redis service containers, with coverage) → on `main`, builds and pushes both the API and Celery worker Docker images to GitHub Container Registry → a deploy stage stub ready to be wired to a real host.
- `.github/workflows/frontend-ci.yml` — `npm install` → lint → `tsc` type-check + `vite build`, using placeholder env vars so the build is verified without needing real credentials in CI.

---

## 17. Limitations (read this before a live demo)

Stated plainly, in the same spirit as the rest of this codebase:

- **ISRO Bhuvan integration is mock-mode by default.** Bhuvan has no public self-serve API key; `backend/app/integrations/isro/bhuvan_client.py` returns clearly-labeled (`is_mock: true`) placeholder scene/boundary data until real NRSC-provisioned credentials are configured (`ISRO_INTEGRATION_MODE=live`). NASA POWER, GIBS, FIRMS, and OpenAQ are all genuinely live integrations.
- **No request rate limiting** on the API yet.
- **No response caching layer** on read-heavy endpoints.
- **Frontend bundle is not code-split** — a single ~9MB JS bundle currently ships on first load.
- **AQI has no historical backfill** — OpenAQ's free tier only exposes current/latest readings, so `air_quality_index` is only ever attached to the most recent day per ingestion run, not backfilled across history.
- **AQI coverage is station-dependent** — several districts (e.g. remote/island districts) have no OpenAQ-reporting station within the 25km search radius, so `air_quality_index` stays honestly `NULL` for those.
- **The Simulation Lab is a statistical scenario tool, not a physical hydrological/atmospheric simulation** — it does not model boundary-condition weather physics.
- **`system_logs` table exists in the schema but isn't currently populated** by the reviewed backend code path.
- **Mapbox/Cesium fallback modes** trigger silently if their respective API tokens aren't configured — verify your deployment environment's tokens before a live demo.
- **`frontend/package-lock.json` may lag `package.json`** — CI currently uses `npm install` rather than the stricter `npm ci` for this reason (see the comment in `.github/workflows/frontend-ci.yml`); regenerate the lockfile and switch back to `npm ci` when convenient.

---

## 18. Future Roadmap

- Provision real ISRO Bhuvan API access and flip `ISRO_INTEGRATION_MODE=live`; add at least one real public Bhuvan WMS layer to the map in the meantime.
- Add response caching (Redis) for `/climate/current` and `/dashboard/overview`.
- Route-level code-splitting (`React.lazy`) for the Digital Twin (Cesium) and Simulation Lab pages.
- API rate limiting (`slowapi` + the already-running Redis instance).
- Expand `missing_signals` coverage — integrate river-gauge level and elevation data for flood, NDVI/soil moisture for drought, as those become available.
- Historical AQI backfill via a paid/alternate AQI data source, if budget allows, to remove the "current reading only" limitation.
- Wire the existing CI/CD deploy stage stub (`.github/workflows/backend-ci.yml`) to a real host.

---

*Built with a real ML pipeline, real (mostly) live data sources, an honest confidence/uncertainty model throughout, and a deliberate policy of showing "no data" instead of a fabricated number wherever real data doesn't exist.*
