import { useEffect, useMemo, useRef, useState } from 'react';
import * as Cesium from 'cesium';
import { Viewer, Entity, PointGraphics, LabelGraphics } from 'resium';
import 'cesium/Build/Cesium/Widgets/widgets.css';
import AppLayout from '../components/layout/AppLayout';
import GlassCard from '../components/ui/GlassCard';
import { ChartSkeleton } from '../components/ui/Skeleton';
import { useDashboardOverview, useDashboardAlerts } from '../hooks/useDashboard';
import { useCurrentClimate, useClimateAsOf, useClimateDataRange } from '../hooks/useClimate';
import { useDistricts } from '../hooks/useDistricts';
import { useSimulationOverlay } from '../hooks/useSimulationOverlay';
import { Bot, FlaskConical, X } from 'lucide-react';

// India's official-ish outline, sourced live from DataMeet's public repo
// (the standard free/open source most India-outline demos use).
const INDIA_OUTLINE_GEOJSON_URL =
  'https://raw.githubusercontent.com/datameet/maps/master/Country/india-composite.geojson';

const CESIUM_ION_TOKEN = import.meta.env.VITE_CESIUM_ION_TOKEN as string | undefined;

const riskLevelColor: Record<string, Cesium.Color> = {
  low: Cesium.Color.fromCssColorString('#6EE7B7'),
  moderate: Cesium.Color.fromCssColorString('#FBBF24'),
  high: Cesium.Color.fromCssColorString('#FF6B35'),
  severe: Cesium.Color.fromCssColorString('#FF3B3B'),
};

function formatTimeAgo(iso: string): string {
  const diffMs = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diffMs / 60_000);
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins} min ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 48) return `${hrs} hr ago`;
  return `${Math.floor(hrs / 24)} days ago`;
}

function Metric({ label, value, unit, sub }: { label: string; value: string; unit?: string; sub?: string }) {
  return (
    <div className="border-b border-glass-border pb-4 last:border-0 last:pb-0">
      <p className="label-eyebrow">{label}</p>
      <p className="mt-1 font-display text-3xl font-semibold text-signal">
        {value}
        {unit && <span className="ml-1 text-base font-normal text-ink-faint">{unit}</span>}
      </p>
      {sub && <p className="mt-0.5 text-[11px] text-ink-faint">{sub}</p>}
    </div>
  );
}

export default function DigitalTwin() {
  const overview = useDashboardOverview();
  const alerts = useDashboardAlerts();
  const districts = useDistricts();
  const dataRange = useClimateDataRange();
  const viewerRef = useRef<Cesium.Viewer | null>(null);

  // dayOffset counts days back from the real latest date in the DB (0 =
  // latest, dataRange.total_days-1 = earliest). Defaults to 0 (latest) as
  // soon as the real range loads, rather than a hardcoded/fake year.
  const [dayOffset, setDayOffset] = useState(0);

  const selectedDate = useMemo(() => {
    if (!dataRange.data?.max_date) return undefined;
    const d = new Date(dataRange.data.max_date);
    d.setDate(d.getDate() - dayOffset);
    return d.toISOString().slice(0, 10);
  }, [dataRange.data?.max_date, dayOffset]);

  const isLatest = dayOffset === 0;
  const liveClimate = useCurrentClimate();
  const asOfClimate = useClimateAsOf(!isLatest ? selectedDate : undefined);
  // At the latest position, use the live-refreshing "current" query (same
  // one Dashboard/Climate Monitor use); scrubbing back in time switches to
  // the real as-of-date query instead of interpolating/faking anything.
  const climate = isLatest ? liveClimate : asOfClimate;

  const { overlay, clearOverlay } = useSimulationOverlay();

  // Real freshness, computed from the actual most-recent record_date in the
  // live data -- not a fake "Live" badge. NASA POWER publishes daily
  // batches (often a few days behind for quality control), so this is
  // usually "X hours/days ago", which is the honest picture rather than
  // implying continuous real-time telemetry.
  const freshness = useMemo(() => {
    const rows = climate.data ?? [];
    if (!isLatest || rows.length === 0) return null;
    const latestDate = rows.reduce<string | null>((max, r) => (!max || r.record_date > max ? r.record_date : max), null);
    if (!latestDate) return null;
    // record_date is a date (no time-of-day), so "ago" is computed from
    // midnight of that date -- honest granularity given the source data.
    return { date: latestDate, label: formatTimeAgo(`${latestDate}T00:00:00Z`) };
  }, [climate.data, isLatest]);

  useEffect(() => {
    if (CESIUM_ION_TOKEN) {
      Cesium.Ion.defaultAccessToken = CESIUM_ION_TOKEN;
    }
  }, []);

  // Load the India outline once the globe is ready, styled to match the
  // reference: a glowing cyan border, no fill.
  useEffect(() => {
    const viewer = viewerRef.current;
    if (!viewer) return;
    let dataSource: Cesium.GeoJsonDataSource | undefined;
    let cancelled = false;

    Cesium.GeoJsonDataSource.load(INDIA_OUTLINE_GEOJSON_URL, {
      stroke: Cesium.Color.CYAN,
      strokeWidth: 2,
      fill: Cesium.Color.CYAN.withAlpha(0.03),
    })
      .then((ds) => {
        if (cancelled) return;
        dataSource = ds;
        viewer.dataSources.add(ds);
      })
      .catch(() => {
        // Non-fatal: the globe and real district markers still work fine
        // without the decorative outline if the geometry fails to load.
      });

    return () => {
      cancelled = true;
      if (dataSource) viewer.dataSources.remove(dataSource, true);
    };
  }, [viewerRef.current]);

  // Real national averages, derived from live climate readings (same data
  // source as the Dashboard/Climate Monitor pages) instead of hardcoded numbers.
  const nationalMetrics = useMemo(() => {
    const rows = climate.data ?? [];
    const avg = (pick: (r: NonNullable<typeof climate.data>[number]) => number | null | undefined) => {
      const vals = rows.map(pick).filter((v): v is number => v != null);
      return vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : null;
    };
    return {
      tempAnomaly: avg((r) => r.temperature_avg_c),
      aqi: avg((r) => r.air_quality_index),
      rainfall: avg((r) => r.precipitation_mm),
    };
  }, [climate.data]);

  const districtIndex = useMemo(() => {
    const map = new Map((districts.data ?? []).map((d) => [d.id, d]));
    return map;
  }, [districts.data]);

  const anomalyFeed = (alerts.data?.alerts ?? []).slice(0, 6);
  const isLoading = overview.isLoading || climate.isLoading || districts.isLoading;

  return (
    <AppLayout title="Digital Twin">
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[280px_1fr_320px]">
        {/* Left: real metrics panel */}
        <GlassCard>
          <div className="mb-4 flex items-center justify-between">
            <p className="label-eyebrow">Metrics</p>
            {freshness && (
              <span className="font-mono text-[10px] text-ink-faint" title={`Latest reading date: ${freshness.date}`}>
                updated {freshness.label}
              </span>
            )}
          </div>
          {isLoading ? (
            <div className="space-y-4">
              <ChartSkeleton height={60} />
              <ChartSkeleton height={60} />
              <ChartSkeleton height={60} />
            </div>
          ) : (
            <div className="space-y-4">
              <Metric
                label="National Temp Anomaly"
                value={nationalMetrics.tempAnomaly != null ? nationalMetrics.tempAnomaly.toFixed(1) : '—'}
                unit="°C"
                sub={isLatest ? 'live district average' : `district average as of ${selectedDate}`}
              />
              <Metric
                label="Avg. National AQI"
                value={nationalMetrics.aqi != null ? nationalMetrics.aqi.toFixed(0) : 'N/A'}
                unit="AQI"
                sub={
                  nationalMetrics.aqi != null
                    ? isLatest
                      ? 'live district average'
                      : `district average as of ${selectedDate}`
                    : 'set OPENAQ_API_KEY to enable'
                }
              />
              <Metric
                label="Rainfall"
                value={nationalMetrics.rainfall != null ? nationalMetrics.rainfall.toFixed(1) : '—'}
                unit="mm"
                sub={isLatest ? 'live district average' : `district average as of ${selectedDate}`}
              />
            </div>
          )}
        </GlassCard>

        {/* Center: the actual 3D globe */}
        <GlassCard hud={false} className="relative min-h-[520px] overflow-hidden p-0 [&_.cesium-viewer-bottom]:hidden">
          <Viewer
            ref={(e) => {
              viewerRef.current = e?.cesiumElement ?? null;
            }}
            full
            timeline={false}
            animation={false}
            baseLayerPicker={false}
            geocoder={false}
            homeButton={false}
            sceneModePicker={false}
            navigationHelpButton={false}
            infoBox={false}
            selectionIndicator={false}
            {...({
              imageryProvider: CESIUM_ION_TOKEN
                ? undefined // undefined lets Viewer use the default Ion imagery (Bing Aerial) once the token is set
                : new Cesium.TileMapServiceImageryProvider({
                    url: Cesium.buildModuleUrl('Assets/Textures/NaturalEarthII'),
                  } as any),
            } as any)}
          >
            {(districts.data ?? []).map((d) => {
              const c = (climate.data ?? []).find((cc) => cc.district_id === d.id);
              return (
                <Entity key={d.id} position={Cesium.Cartesian3.fromDegrees(d.longitude, d.latitude)} name={d.name}>
                  <PointGraphics
                    pixelSize={8}
                    color={Cesium.Color.CYAN}
                    outlineColor={Cesium.Color.BLACK.withAlpha(0.6)}
                    outlineWidth={1}
                  />
                  <LabelGraphics
                    text={`${d.name}${c?.temperature_avg_c != null ? ` · ${c.temperature_avg_c.toFixed(1)}°C` : ''}`}
                    font="11px monospace"
                    fillColor={Cesium.Color.WHITE}
                    pixelOffset={new Cesium.Cartesian2(0, -14)}
                    showBackground
                    backgroundColor={Cesium.Color.BLACK.withAlpha(0.6)}
                    scaleByDistance={new Cesium.NearFarScalar(1.5e6, 1, 8e6, 0)}
                  />
                </Entity>
              );
            })}

            {/* Simulation-on-twin: the most recently run Simulation Lab
                scenario, rendered as a real highlighted marker at that
                district's real coordinates -- colored by the model's actual
                predicted risk level, not a decorative pulse. */}
            {overlay && (
              <Entity
                position={Cesium.Cartesian3.fromDegrees(overlay.longitude, overlay.latitude)}
                name={`${overlay.districtName} (simulated)`}
              >
                <PointGraphics
                  pixelSize={18}
                  color={(riskLevelColor[overlay.riskLevel] ?? Cesium.Color.MAGENTA).withAlpha(0.35)}
                  outlineColor={riskLevelColor[overlay.riskLevel] ?? Cesium.Color.MAGENTA}
                  outlineWidth={3}
                />
                <LabelGraphics
                  text={`⚠ ${overlay.districtName} · ${overlay.disasterType} sim · risk ${overlay.riskIndex}/100`}
                  font="12px monospace"
                  fillColor={riskLevelColor[overlay.riskLevel] ?? Cesium.Color.MAGENTA}
                  pixelOffset={new Cesium.Cartesian2(0, -22)}
                  showBackground
                  backgroundColor={Cesium.Color.BLACK.withAlpha(0.75)}
                  scaleByDistance={new Cesium.NearFarScalar(1.5e6, 1, 8e6, 0)}
                />
              </Entity>
            )}
          </Viewer>
          {!CESIUM_ION_TOKEN && (
            <div className="pointer-events-none absolute bottom-3 left-3 rounded-md border border-glass-border bg-void-700/80 px-2.5 py-1.5 font-mono text-[10px] text-ink-faint backdrop-blur">
              NO CESIUM ION TOKEN · OFFLINE IMAGERY
            </div>
          )}
          {overlay && (
            <div className="absolute right-3 top-3 max-w-xs rounded-lg border border-signal/30 bg-void-800/90 p-3 backdrop-blur">
              <div className="flex items-start justify-between gap-2">
                <p className="flex items-center gap-1.5 font-mono text-[11px] text-signal">
                  <FlaskConical size={12} /> Simulation Overlay
                </p>
                <button onClick={clearOverlay} className="text-ink-faint hover:text-ink-primary">
                  <X size={14} />
                </button>
              </div>
              <p className="mt-1.5 text-sm font-medium text-ink-primary">
                {overlay.districtName}, {overlay.state}
              </p>
              <p className="mt-0.5 text-xs capitalize text-ink-muted">
                {overlay.disasterType} scenario · risk {overlay.riskIndex}/100 ({overlay.riskLevel}) · {overlay.confidencePct}% confidence
              </p>
              <p className="mt-1.5 text-[10px] text-ink-faint">
                From Simulation Lab, generated {new Date(overlay.generatedAt).toLocaleString('en-IN')}. This is a
                what-if scenario overlay, not a live reading.
              </p>
            </div>
          )}
        </GlassCard>

        {/* Right: real anomaly feed from live alerts */}
        <GlassCard>
          <p className="label-eyebrow mb-4">Anomaly Feed</p>
          <div className="flex max-h-[440px] flex-col gap-3 overflow-y-auto pr-1">
            {alerts.isLoading && <p className="text-xs text-ink-faint">Loading alerts…</p>}
            {!alerts.isLoading && anomalyFeed.length === 0 && (
              <p className="text-xs text-ink-faint">No active anomalies right now.</p>
            )}
            {anomalyFeed.map((a) => {
              const district = districtIndex.get(a.district_id);
              return (
                <div key={a.id} className="flex items-start gap-2.5 rounded-lg border border-glass-border bg-white/[0.02] p-3">
                  <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-sat-red" />
                  <div className="min-w-0">
                    <p className="text-sm font-medium leading-snug text-ink-primary">
                      {district ? `${district.name}, ${district.state}` : a.title}
                    </p>
                    <p className="mt-0.5 text-xs capitalize text-ink-muted">{a.disaster_type} · {a.title}</p>
                    <p className="mt-0.5 font-mono text-[10px] text-ink-faint">
                      {new Date(a.created_at).toLocaleString('en-IN')}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        </GlassCard>
      </div>

      {/* Timeline scrubber -- bounded by the real min/max dates in
          climate_data (via /climate/data-range), driving a real /climate/as-of
          query per position. Honest about having no data yet if the DB is
          empty rather than showing a fake decorative range. */}
      <div className="mt-4">
        <GlassCard>
          <div className="mb-2 flex items-center justify-between">
            <div>
              <p className="label-eyebrow">Temporal Playback</p>
              <p className="font-display text-sm text-ink-primary">Climate reconstruction timeline</p>
            </div>
            <span className="flex items-center gap-1.5 rounded-full border border-signal/30 bg-signal/10 px-2.5 py-1 font-mono text-[11px] text-signal">
              <Bot size={12} /> {isLatest ? 'Live' : selectedDate}
            </span>
          </div>
          {dataRange.data && dataRange.data.total_days > 1 ? (
            <>
              <input
                type="range"
                min={0}
                max={dataRange.data.total_days - 1}
                step={1}
                value={dayOffset}
                onChange={(e) => setDayOffset(Number(e.target.value))}
                className="w-full accent-signal"
              />
              <div className="mt-2 flex justify-between font-mono text-[10px] text-ink-faint">
                <span>{dataRange.data.min_date}</span>
                <span>{dataRange.data.max_date} (latest)</span>
              </div>
            </>
          ) : (
            <p className="py-2 text-xs text-ink-faint">
              Not enough historical data backfilled yet to scrub through time -- run{' '}
              <code className="rounded bg-white/5 px-1 py-0.5">scripts/backfill_climate.py</code> with a wider date
              range to enable this.
            </p>
          )}
        </GlassCard>
      </div>
    </AppLayout>
  );
}
