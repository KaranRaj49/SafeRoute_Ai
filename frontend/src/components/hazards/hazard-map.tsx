import { useMemo } from "react";
import { GeoJSON, MapContainer, TileLayer, useMapEvents } from "react-leaflet";
import L, { type LatLngExpression, type LeafletMouseEvent } from "leaflet";
import type { FeatureCollection, Point } from "geojson";
import type { HazardResponse } from "../../types/backend";

const karachi: LatLngExpression = [24.8607, 67.0011];
const severityColors: Record<HazardResponse["severity"], string> = {
  low: "#729a8c", medium: "#c9953f", high: "#c66e4c", critical: "#a94a4c",
};
const routeColors = ["#287f70", "#4d72a5", "#bf8439", "#855c9b"];

interface Props {
  incidents: HazardResponse[];
  selectedId?: string | null;
  onSelect?: (incident: HazardResponse) => void;
  onPick?: (latitude: number, longitude: number) => void;
  routeGeometries?: Array<{ id: string; geometry: GeoJSON.Geometry }>;
}

function ClickPicker({ onPick }: { onPick?: Props["onPick"] }) {
  useMapEvents({ click: (event: LeafletMouseEvent) => onPick?.(event.latlng.lat, event.latlng.lng) });
  return null;
}

export function HazardMap({ incidents, selectedId, onSelect, onPick, routeGeometries = [] }: Props) {
  const features = useMemo<FeatureCollection<Point, { id: string; incident: HazardResponse }>>(() => ({
    type: "FeatureCollection",
    features: incidents.filter((item) => Number.isFinite(item.latitude) && Number.isFinite(item.longitude)).map((incident) => ({
      type: "Feature",
      id: incident.id,
      geometry: { type: "Point", coordinates: [incident.longitude, incident.latitude] },
      properties: { id: incident.id, incident },
    })),
  }), [incidents]);

  return (
    <div className="full-hazard-map">
      <MapContainer center={karachi} zoom={11} scrollWheelZoom className="full-map" aria-label="Live hazard map of Karachi">
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        <ClickPicker onPick={onPick} />
        <GeoJSON
          key={features.features.map((feature) => feature.id).join(":") + selectedId}
          data={features}
          pointToLayer={(feature, latlng) => {
            const incident = feature.properties?.incident as HazardResponse;
            return L.circleMarker(latlng, {
              radius: incident.id === selectedId ? 10 : incident.is_simulated ? 7 : 6,
              color: incident.is_simulated ? "#7b5b22" : "#fff",
              weight: incident.is_simulated ? 2.5 : 2,
              dashArray: incident.is_simulated ? "3 2" : undefined,
              fillColor: severityColors[incident.severity], fillOpacity: 0.92,
            });
          }}
          onEachFeature={(feature, layer) => {
            const incident = feature.properties?.incident as HazardResponse;
            layer.bindTooltip(`${incident.title}${incident.is_simulated ? " · SIMULATED" : ""}`);
            layer.on("click", () => onSelect?.(incident));
          }}
        />
        {routeGeometries.map(({ id, geometry }, index) => <GeoJSON key={id} data={geometry as GeoJSON.GeoJsonObject} style={{ color: routeColors[index % routeColors.length], weight: 5, opacity: .84 }} />)}
      </MapContainer>
      {onPick && <div className="map-pick-hint">Click the map to set the report location</div>}
      <div className="hazard-map-legend">{routeGeometries.length > 0 ? <><span>Route alternatives</span>{routeGeometries.map(({ id }, index) => <span key={id}><i style={{ background: routeColors[index % routeColors.length], borderRadius: 1 }} />Route {index + 1}</span>)}</> : <><span>Severity</span>{Object.entries(severityColors).map(([severity, color]) => <span key={severity}><i style={{ background: color }} />{severity}</span>)}<span><i className="legend-simulated" />simulated</span></>}</div>
      <div className="map-attribution-note">Map tiles © OpenStreetMap contributors</div>
    </div>
  );
}
