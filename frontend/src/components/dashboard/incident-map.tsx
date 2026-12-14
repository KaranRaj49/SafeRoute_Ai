import { useMemo, useState } from "react";
import { CircleMarker, MapContainer, Popup, TileLayer, Tooltip } from "react-leaflet";
import type { LatLngExpression } from "leaflet";
import type { HazardResponse } from "../../types/backend";
import { Badge } from "../ui/badge";
import { titleCase } from "../../lib/format";

const karachiCenter: LatLngExpression = [24.8607, 67.0011];

const markerColor: Record<HazardResponse["severity"], string> = {
  low: "#729a8c",
  medium: "#c9953f",
  high: "#c66e4c",
  critical: "#a94a4c",
};

interface IncidentMapProps {
  incidents: HazardResponse[];
}

export function IncidentMap({ incidents }: IncidentMapProps) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const locatableIncidents = useMemo(
    () => incidents.filter((incident) => Number.isFinite(incident.latitude) && Number.isFinite(incident.longitude)),
    [incidents],
  );

  return (
    <div className="incident-map-frame">
      <MapContainer
        center={karachiCenter}
        zoom={11}
        scrollWheelZoom={false}
        className="incident-map"
        aria-label="Map showing reported active incidents in Karachi"
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {locatableIncidents.map((incident) => (
          <CircleMarker
            key={incident.id}
            center={[incident.latitude, incident.longitude]}
            radius={selectedId === incident.id ? 9 : 6}
            pathOptions={{
              color: "#ffffff",
              weight: 2,
              fillColor: markerColor[incident.severity],
              fillOpacity: 0.92,
            }}
            eventHandlers={{ click: () => setSelectedId(incident.id) }}
          >
            <Tooltip>{incident.title}</Tooltip>
            <Popup>
              <div className="map-popup-title">{incident.title}</div>
              <div className="map-popup-location">{incident.address_text ?? incident.area_name ?? "Location label unavailable"}</div>
              <div className="map-popup-meta">
                <Badge tone={incident.is_simulated ? "amber" : "neutral"}>
                  {incident.is_simulated ? "SIMULATED" : titleCase(incident.verification_status)}
                </Badge>
              </div>
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
      {locatableIncidents.length === 0 && (
        <div className="map-empty-overlay">
          <span>No active incident coordinates in the returned records</span>
        </div>
      )}
      <div className="map-attribution-note">Map tiles © OpenStreetMap contributors</div>
      <div className="map-legend" aria-label="Marker severity legend">
        <span><i className="legend-dot legend-low" />Low</span>
        <span><i className="legend-dot legend-medium" />Medium</span>
        <span><i className="legend-dot legend-high" />High</span>
        <span><i className="legend-dot legend-critical" />Critical</span>
      </div>
    </div>
  );
}
