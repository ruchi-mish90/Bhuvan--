import { useEffect, useRef, useState } from 'react';
import mapboxgl from 'mapbox-gl';
import 'mapbox-gl/dist/mapbox-gl.css';
import { MapContainer, TileLayer, CircleMarker, Popup } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import { DistrictReading } from '../../types';

const MAPBOX_TOKEN = import.meta.env.VITE_MAPBOX_TOKEN as string | undefined;

const severityHex: Record<DistrictReading['severity'], string> = {
  critical: '#FB7185',
  warning: '#FF6B35',
  watch: '#FBBF24',
  nominal: '#6EE7B7',
};

/**
 * Real, tokenless map: Leaflet + CartoDB's free dark-matter tiles (no API key,
 * no signup — just requires the attribution link, which is included below).
 * This replaces the old schematic radar-grid fallback with actual geography
 * (real coastlines/borders), while still plotting live district data.
 */
function LeafletMap({ data }: { data: DistrictReading[] }) {
  return (
    <div className="relative h-full w-full overflow-hidden rounded-lg [&_.leaflet-container]:h-full [&_.leaflet-container]:w-full [&_.leaflet-container]:bg-void-600">
      <MapContainer center={[22.5, 80.5]} zoom={4.2} scrollWheelZoom={false} attributionControl={true}>
        <TileLayer
          url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>'
        />
        {data.map((d) => (
          <CircleMarker
            key={d.id}
            center={[d.lat, d.lng]}
            radius={7}
            pathOptions={{
              color: severityHex[d.severity],
              fillColor: severityHex[d.severity],
              fillOpacity: 0.85,
              weight: 2,
            }}
          >
            <Popup>
              <span className="font-mono text-xs">{d.district} · risk {d.riskIndex}</span>
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  );
}

export default function IndiaMap({ data }: { data: DistrictReading[] }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<mapboxgl.Map | null>(null);
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!MAPBOX_TOKEN || !containerRef.current) {
      setFailed(true);
      return;
    }
    try {
      mapboxgl.accessToken = MAPBOX_TOKEN;
      const map = new mapboxgl.Map({
        container: containerRef.current,
        style: 'mapbox://styles/mapbox/dark-v11',
        center: [80.5, 22.5],
        zoom: 3.6,
        attributionControl: false,
      });
      mapRef.current = map;
      map.on('load', () => {
        setReady(true);
        data.forEach((d) => {
          const el = document.createElement('div');
          el.style.width = '10px';
          el.style.height = '10px';
          el.style.borderRadius = '9999px';
          el.style.background = severityHex[d.severity];
          el.style.boxShadow = '0 0 8px rgba(0,0,0,0.6)';
          new mapboxgl.Marker(el).setLngLat([d.lng, d.lat]).setPopup(new mapboxgl.Popup({ offset: 12 }).setText(`${d.district} · risk ${d.riskIndex}`)).addTo(map);
        });
      });
      map.on('error', () => setFailed(true));
      return () => map.remove();
    } catch {
      setFailed(true);
    }
  }, []);

  if (failed) return <LeafletMap data={data} />;

  return (
    <div className="relative h-full w-full overflow-hidden rounded-lg">
      <div ref={containerRef} className="h-full w-full" />
      {!ready && <div className="absolute inset-0 flex items-center justify-center bg-void-600 text-xs text-ink-faint">Acquiring satellite lock…</div>}
    </div>
  );
}
