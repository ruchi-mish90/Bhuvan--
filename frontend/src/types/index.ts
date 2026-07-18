export type Severity = 'nominal' | 'watch' | 'warning' | 'critical';

export interface StatMetric {
  id: string;
  label: string;
  value: string;
  unit?: string;
  delta?: number; // percent change
  deltaLabel?: string;
  severity?: Severity;
  icon?: string;
  sparkline?: number[];
}

export interface DistrictReading {
  id: string;
  district: string;
  state: string;
  lat: number;
  lng: number;
  tempAnomaly: number; // deg C vs baseline
  aqi: number | null; // null = no AQI reading yet (no nearby OpenAQ station / key not configured), NOT zero
  rainfallDeviation: number; // percent
  riskIndex: number; // 0-100
  severity: Severity;
  population?: number;
}

export interface TimeSeriesPoint {
  date: string;
  value: number | null; // null = no reading for this day, distinct from a real 0
  baseline?: number;
}

export interface AnomalySeries {
  id: string;
  name: string;
  unit: string;
  color: string;
  data: TimeSeriesPoint[];
}

export interface AlertItem {
  id: string;
  title: string;
  description: string;
  severity: Severity;
  region: string;
  timestamp: string;
  category: 'flood' | 'cyclone' | 'heatwave' | 'drought' | 'wildfire' | 'landslide' | 'air-quality';
  read?: boolean;
}

export interface ForecastPoint {
  date: string;
  predicted: number;
  confidenceLow: number;
  confidenceHigh: number;
}

export interface SatellitePass {
  id: string;
  name: string;
  norad: string;
  purpose: string;
  altitudeKm: number;
  inclination: number;
  nextPassUtc: string;
  status: 'active' | 'standby' | 'maintenance';
}

export interface DisasterPrediction {
  id: string;
  type: 'flood' | 'cyclone' | 'heatwave' | 'drought' | 'wildfire' | 'landslide';
  region: string;
  state: string;
  probability: number; // 0-100
  etaHours: number;
  severity: Severity;
  affectedPopulationEstimate: number;
  trend: 'rising' | 'stable' | 'falling';
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  attachedInsight?: string;
}

export interface ReportItem {
  id: string;
  title: string;
  type: 'Climate Summary' | 'Disaster Risk' | 'Satellite Coverage' | 'District Deep-Dive' | 'Custom';
  region: string;
  createdAt: string;
  status: 'ready' | 'generating' | 'scheduled';
  pages: number;
  format: 'PDF' | 'CSV' | 'GeoJSON';
}

export interface SimulationScenario {
  id: string;
  name: string;
  description: string;
  parameters: {
    emissionsScenario: 'SSP1-2.6' | 'SSP2-4.5' | 'SSP3-7.0' | 'SSP5-8.5';
    year: number;
    seaLevelRiseCm: number;
    tempIncrease: number;
  };
}

export interface NotificationItem {
  id: string;
  title: string;
  message: string;
  severity: Severity;
  timestamp: string;
  read: boolean;
}

export interface NavItem {
  label: string;
  path: string;
  icon: string;
  badge?: number;
}
