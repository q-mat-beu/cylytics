import 'leaflet/dist/leaflet.css';
import { useEffect } from 'react';
import { CircleMarker, MapContainer, Polyline, TileLayer, useMap } from 'react-leaflet';
import type { LatLon } from '../api/types';

function FitBounds({ bounds }: { bounds: [LatLon, LatLon] }) {
  const map = useMap();
  useEffect(() => {
    map.fitBounds(bounds, { padding: [20, 20] });
  }, [bounds, map]);
  return null;
}

export function RouteMap({ route, bounds }: { route: LatLon[]; bounds: [LatLon, LatLon] | null }) {
  if (route.length < 2 || !bounds) {
    return <p className="empty">No GPS route for this ride (indoor / trainer).</p>;
  }
  const center = route[Math.floor(route.length / 2)];
  return (
    <MapContainer center={center} zoom={12} scrollWheelZoom={false} className="route-map">
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <Polyline positions={route} pathOptions={{ color: '#fc5200', weight: 4 }} />
      <CircleMarker
        center={route[0]}
        radius={6}
        pathOptions={{ color: '#3fbf63', fillOpacity: 1 }}
      />
      <CircleMarker
        center={route[route.length - 1]}
        radius={6}
        pathOptions={{ color: '#e5484d', fillOpacity: 1 }}
      />
      <FitBounds bounds={bounds} />
    </MapContainer>
  );
}
