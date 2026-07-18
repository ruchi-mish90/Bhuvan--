// Mirrors app/schemas/*.py. Keep in sync manually, or generate from
// /api/openapi.json with `openapi-typescript` for larger schemas.

export type DisasterType = "flood" | "cyclone" | "drought" | "heatwave";
export type RiskLevel = "low" | "moderate" | "high" | "severe";
export type AlertStatus = "active" | "resolved" | "expired";
export type SimulationStatus = "queued" | "running" | "completed" | "failed";
export type ReportStatus = "pending" | "generating" | "ready" | "failed";
export type ReportType = "district_summary" | "disaster_risk" | "climate_trend" | "custom";
export type MessageRole = "user" | "assistant" | "system";
export type NotificationType = "alert" | "simulation" | "report" | "system";

export interface District {
  id: string;
  name: string;
  state: string;
  code: string;
  latitude: number;
  longitude: number;
  population?: number | null;
  area_sq_km?: number | null;
  geojson_url?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ClimateCurrent {
  district_id: string;
  district_name: string;
  record_date: string;
  temperature_avg_c?: number | null;
  humidity_pct?: number | null;
  precipitation_mm?: number | null;
  wind_speed_ms?: number | null;
  air_quality_index?: number | null;
}

export interface ClimateDataPoint {
  id: string;
  district_id: string;
  record_date: string;
  temperature_avg_c?: number | null;
  temperature_min_c?: number | null;
  temperature_max_c?: number | null;
  humidity_pct?: number | null;
  precipitation_mm?: number | null;
  wind_speed_ms?: number | null;
  solar_radiation_kwh_m2?: number | null;
  air_quality_index?: number | null;
  source: string;
}

export interface ClimateTrend {
  district_id: string;
  metric: string;
  points: { record_date: string; temperature_avg_c?: number | null; precipitation_mm?: number | null; humidity_pct?: number | null }[];
  trend_direction: "rising" | "falling" | "stable";
  change_pct: number;
}

/** One 'Why?' bullet for a specific prediction -- see app/ml/explain.py.
 * `contribution_pct` is this factor's share of the total signal behind
 * THIS prediction (they sum to ~100 across top_factors), not a generic
 * global importance score. */
export interface ExplanationFactor {
  factor: string;
  contribution_pct: number;
  direction: "increases_risk" | "decreases_risk" | "neutral";
}

/** The four independently-computed 0-100 sub-scores behind confidence_pct
 * (see app/ml/confidence.py) -- lets the UI show WHICH factor is limiting
 * confidence, not just the final number. */
export interface ConfidenceComponents {
  coverage_pct: number;
  completeness_pct: number;
  stability_pct: number;
  quality_pct: number;
}

/** Full XAI card contents: risk score, confidence (numeric + label), which
 * computation path produced it, the ranked factors behind it, and (when
 * available) the full confidence breakdown -- real years of training
 * history, real historical extreme-event count, and this district's own
 * recent data completeness.
 * `explanation_method` is one of:
 *   - "exact_tree_ensemble_decomposition": real trained-model path, exact
 *     (not sampled/approximated) per-feature attribution for this input row
 *   - "heuristic_weighted_formula": the documented fallback formula's own
 *     weighted terms, used when there isn't yet enough pooled history to
 *     train a model
 *   - "insufficient_data": no history at all for this district/metric yet */
export interface PredictionExplanation {
  risk_score: number;
  confidence_pct: number;
  confidence_level: "High" | "Moderate" | "Low";
  model_version: string;
  explanation_method: "exact_tree_ensemble_decomposition" | "heuristic_weighted_formula" | "insufficient_data";
  top_factors: ExplanationFactor[];
  training_years?: number | null;
  historical_events?: number | null;
  data_availability_pct?: number | null;
  confidence_components?: ConfidenceComponents | null;
}

/** Deterministic population-exposure / economic-loss estimate (see backend
 * app.services.impact_estimation) -- the SAME figures a recommendation's
 * reason text cites, never a second independently-computed set. */
export interface ImpactEstimate {
  estimated_exposed_population: number;
  exposed_population_range: [number, number] | number[];
  estimated_economic_loss_usd: number;
  economic_loss_range_usd: [number, number] | number[];
  affected_radius_km: number;
  district_population: number;
  district_area_sq_km: number;
  exposure_fraction: number;
  infrastructure_risk?: number | null;
}

export type RecommendationPriority = 'critical' | 'high' | 'medium' | 'low';
export type RecommendationCategory =
  | 'evacuation'
  | 'resource_deployment'
  | 'infrastructure'
  | 'public_safety'
  | 'monitoring'
  | 'economic_relief';

/** One action from the backend's rule-based recommendation engine (see
 * app/services/recommendation_engine.py). `reason` cites the actual risk
 * level/population/infrastructure/economic figures that triggered THIS
 * specific action for THIS specific prediction -- never a generic canned
 * sentence, and never the same list for every "High" risk prediction. */
export interface Recommendation {
  id: string;
  action: string;
  category: RecommendationCategory;
  priority: RecommendationPriority;
  reason: string;
}

export interface DisasterDistrictRisk {
  district_id: string;
  district_name: string;
  state: string;
  risk_score: number;
  risk_level: RiskLevel;
  probability_pct?: number | null;
  confidence_pct?: number | null;
  explanation?: PredictionExplanation | null;
  impact?: ImpactEstimate | null;
  recommendations?: Recommendation[];
}

export interface DisasterOverview {
  disaster_type: DisasterType;
  generated_at: string;
  national_risk_score: number;
  high_risk_district_count: number;
  districts: DisasterDistrictRisk[];
}

export interface SatelliteImage {
  id: string;
  district_id?: string | null;
  capture_date: string;
  layer_type: string;
  image_url: string;
  thumbnail_url?: string | null;
  bounding_box?: string | null;
  resolution_m?: number | null;
  provider: string;
  cloud_cover_pct?: number | null;
}

export interface SatelliteLayer {
  layer_id: string;
  layer_name: string;
  provider: string;
  description: string;
  tile_url_template: string;
  default_opacity: number;
}

export interface Simulation {
  id: string;
  district_id: string;
  disaster_type: DisasterType;
  status: SimulationStatus;
  progress_pct: number;
  result?: Record<string, unknown> | null;
  error_message?: string | null;
}

export interface SimulationRunRequest {
  district_id: string;
  disaster_type: DisasterType;
  parameters?: Record<string, unknown>;
}

export interface Report {
  id: string;
  title: string;
  report_type: ReportType;
  status: ReportStatus;
  file_url?: string | null;
  file_format: string;
}

export interface ChatMessage {
  id: string;
  session_id: string;
  role: MessageRole;
  content: string;
}

export interface ChatResponse {
  session_id: string;
  reply: string;
  messages: ChatMessage[];
}

export interface Notification {
  id: string;
  type: NotificationType;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
  updated_at: string;
}

export interface Alert {
  id: string;
  district_id: string;
  title: string;
  message: string;
  status: AlertStatus;
  severity: RiskLevel;
  disaster_type: DisasterType;
  created_at: string;
  updated_at: string;
}

export interface AQIDistrictForecast {
  district_id: string;
  district_name: string;
  state: string;
  predicted_aqi?: number | null;
  aqi_category?: string | null;
  model_version: string;
  confidence_pct: number;
  explanation?: PredictionExplanation | null;
  impact?: ImpactEstimate | null;
  recommendations?: Recommendation[];
}

export interface AQIOverview {
  generated_at: string;
  horizon_days: number;
  districts: AQIDistrictForecast[];
}

export interface TrendPoint {
  date: string;
  value: number;
  sample_count: number;
}

export interface HistoricalEpisode {
  start_date: string;
  end_date: string;
  duration_days: number;
  peak_value: number;
  metric: string;
}

export interface HistoricalDateRange {
  start: string;
  end: string;
}

/** Every field here is derived from this district's own real ingested
 * climate_data rows (see backend HistoricalTrendsService) -- never
 * fabricated. `data_available: false` means the district exists but has
 * no ingested readings yet, not an error. */
export interface HistoricalTrends {
  district_id: string;
  district_name: string;
  state: string;
  data_available: boolean;
  record_count: number;
  date_range: HistoricalDateRange | null;
  resolution: 'daily' | 'weekly' | 'monthly' | 'none';
  rainfall_trend: TrendPoint[];
  temperature_trend: TrendPoint[];
  aqi_trend: TrendPoint[];
  flood_history: HistoricalEpisode[];
  heatwave_history: HistoricalEpisode[];
  drought_events: HistoricalEpisode[];
  note: string;
}

export interface DashboardMetric {
  label: string;
  value: number;
  unit: string;
  change_pct: number;
  trend: "up" | "down" | "flat";
}

export interface DashboardOverview {
  total_districts_monitored: number;
  active_alerts_count: number;
  highest_risk_districts: DisasterDistrictRisk[];
  metrics: DashboardMetric[];
}

export type HealthStatus = "excellent" | "good" | "moderate" | "poor" | "critical";

export interface DistrictHealth {
  district_id: string;
  district_name: string;
  state: string;
  rank: number;
  health_score: number;
  health_status: HealthStatus;
  temperature_score: number;
  air_quality_score: number;
  resilience_score: number;
  alert_score: number;
  dominant_risk_type: DisasterType;
  dominant_risk_score: number;
  active_alerts_count: number;
  has_data: boolean;
}

export interface DistrictHealthList {
  generated_at: string;
  national_avg_health_score: number;
  healthiest_district?: DistrictHealth | null;
  most_critical_district?: DistrictHealth | null;
  districts: DistrictHealth[];
}

export interface DistrictHealthTrendPoint {
  date: string;
  health_score: number;
}

export interface DistrictHealthDetail extends DistrictHealth {
  trend: DistrictHealthTrendPoint[];
}
