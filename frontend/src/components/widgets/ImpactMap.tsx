import { MapContainer, TileLayer, Polygon, CircleMarker, Popup } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';

interface GeoJsonFeature {
  type: 'Feature';
  properties: Record<string, any>;
  geometry: { type: string; coordinates: any };
}

interface InfraPoint {
  name: string;
  latitude: number;
  longitude: number;
  road_type?: string;
}

interface ImpactGis {
  type: 'FeatureCollection';
  features: GeoJsonFeature[];
  real_boundary_available: boolean;
  boundary_source: string | null;
  secondary_exposure_districts: { id: string; name: string; state: string; distance_km: number; latitude: number; longitude: number }[];
  infrastructure?: { hospitals: InfraPoint[]; shelters: InfraPoint[]; roads: InfraPoint[]; rivers: InfraPoint[] };
  infrastructure_source?: string;
}

/** Real Leaflet map (free CartoDB tiles, no token) rendering the simulation
 * engine's actual returned GeoJSON: the estimated affected-radius circle,
 * the real district administrative boundary (when available), real nearby
 * districts, and real nearby infrastructure from OpenStreetMap. */
export default function ImpactMap({ gis }: { gis: ImpactGis }) {
  const radiusFeature = gis.features.find((f) => f.properties.kind === 'estimated_affected_radius');
  const epicenterFeature = gis.features.find((f) => f.properties.kind === 'epicenter');
  const realBoundaryFeature = gis.features.find((f) => f.properties.kind === 'real_district_boundary');

  if (!radiusFeature || !epicenterFeature) {
    return <div className="flex h-64 items-center justify-center text-xs text-ink-faint">No GIS data for this scenario.</div>;
  }

  const radiusLatLngs: [number, number][] = radiusFeature.geometry.coordinates[0].map(
    ([lng, lat]: [number, number]) => [lat, lng]
  );
  const [epiLng, epiLat] = epicenterFeature.geometry.coordinates;

  // A real district boundary can be a Polygon or MultiPolygon; normalize to
  // a flat list of ring paths so Leaflet can render either shape uniformly.
  const boundaryRings: [number, number][][] = [];
  if (realBoundaryFeature) {
    const geom = realBoundaryFeature.geometry;
    const toLatLng = (ring: [number, number][]) => ring.map(([lng, lat]) => [lat, lng] as [number, number]);
    if (geom.type === 'Polygon') {
      geom.coordinates.forEach((ring: [number, number][]) => boundaryRings.push(toLatLng(ring)));
    } else if (geom.type === 'MultiPolygon') {
      geom.coordinates.forEach((poly: [number, number][][]) => poly.forEach((ring) => boundaryRings.push(toLatLng(ring))));
    }
  }

  const infra = gis.infrastructure;

  return (
    <div className="h-72 w-full overflow-hidden rounded-lg [&_.leaflet-container]:h-full [&_.leaflet-container]:w-full [&_.leaflet-container]:bg-void-600">
      <MapContainer center={[epiLat, epiLng]} zoom={9} scrollWheelZoom={false}>
        <TileLayer
          url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
          attribution='&copy; OpenStreetMap contributors &copy; CARTO'
        />

        {boundaryRings.map((ring, i) => (
          <Polygon key={`boundary-${i}`} positions={ring} pathOptions={{ color: '#00D9FF', fillOpacity: 0, weight: 2, dashArray: '4 3' }}>
            <Popup>Real administrative boundary ({gis.boundary_source})</Popup>
          </Polygon>
        ))}

        <Polygon
          positions={radiusLatLngs}
          pathOptions={{ color: '#FF6B35', fillColor: '#FF6B35', fillOpacity: 0.15, weight: 2 }}
        >
          <Popup>Estimated affected radius (model-derived, not an official boundary)</Popup>
        </Polygon>

        <CircleMarker center={[epiLat, epiLng]} radius={6} pathOptions={{ color: '#FF6B35', fillColor: '#FF6B35', fillOpacity: 1 }}>
          <Popup>{epicenterFeature.properties.district} (epicenter)</Popup>
        </CircleMarker>

        {gis.secondary_exposure_districts.map((d) => (
          <CircleMarker
            key={d.id}
            center={[d.latitude, d.longitude]}
            radius={5}
            pathOptions={{ color: '#FBBF24', fillColor: '#FBBF24', fillOpacity: 0.9 }}
          >
            <Popup>{d.name}, {d.state} · {d.distance_km}km away</Popup>
          </CircleMarker>
        ))}

        {infra?.hospitals.map((h, i) => (
          <CircleMarker key={`h-${i}`} center={[h.latitude, h.longitude]} radius={4} pathOptions={{ color: '#6EE7B7', fillColor: '#6EE7B7', fillOpacity: 1 }}>
            <Popup>🏥 {h.name}</Popup>
          </CircleMarker>
        ))}
        {infra?.shelters.map((s, i) => (
          <CircleMarker key={`s-${i}`} center={[s.latitude, s.longitude]} radius={4} pathOptions={{ color: '#A78BFA', fillColor: '#A78BFA', fillOpacity: 1 }}>
            <Popup>🛖 {s.name} (shelter)</Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  );
}
