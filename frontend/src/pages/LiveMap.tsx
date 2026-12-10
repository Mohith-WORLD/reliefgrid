import React, { useState } from "react";
import L from "leaflet";
import {
  Circle,
  MapContainer,
  Marker,
  Polygon,
  Polyline,
  Popup,
  TileLayer,
} from "react-leaflet";
import { AlertTriangle, Layers, Navigation, ShieldAlert, Zap } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import type {
  AffectedZone,
  Delivery,
  EmergencyRequest,
  RoadDisruption,
  RoadSegment,
  Supplier,
  Vehicle,
  Warehouse,
} from "../types";

interface LiveMapProps {
  zones: AffectedZone[];
  requests: EmergencyRequest[];
  warehouses: Warehouse[];
  suppliers: Supplier[];
  vehicles: Vehicle[];
  deliveries: Delivery[];
  disruptions: RoadDisruption[];
  roadSegments: RoadSegment[];
  onTriggerDisruptionOnSegment: (segmentId: string) => void;
}

const makeDivIcon = (
  label: string,
  bg: string,
  border: string,
  shape: "circle" | "square" = "circle",
  pulse = false
) =>
  L.divIcon({
    className: "custom-relief-marker",
    html: `<div class="${pulse ? "beacon-critical" : ""}" style="background:${bg};border:1.5px solid ${border};color:#f8fafc;font-family:'JetBrains Mono',monospace;font-size:10px;font-weight:700;padding:2px 7px;border-radius:${
      shape === "square" ? "5px" : "999px"
    };white-space:nowrap;box-shadow:0 4px 14px rgba(0,0,0,0.75);transform:translate(-50%,-50%);letter-spacing:0.03em;">${label}</div>`,
    iconSize: [0, 0],
    iconAnchor: [0, 0],
  });

export const LiveMap: React.FC<LiveMapProps> = ({
  zones,
  requests,
  warehouses,
  suppliers,
  vehicles,
  deliveries,
  disruptions,
  roadSegments,
  onTriggerDisruptionOnSegment,
}) => {
  const [showRoadNetwork, setShowRoadNetwork] = useState(true);
  const [showSuppliers, setShowSuppliers] = useState(true);
  const [selectedDeliveryId, setSelectedDeliveryId] = useState<number | null>(null);
  const [manualSegmentId, setManualSegmentId] = useState<string>("");

  const selectedDelivery =
    deliveries.find((d) => d.id === selectedDeliveryId) || deliveries[0] || null;

  const activeDisruptions = disruptions.filter((d) => d.is_active);
  const blockedSegIds = new Set(activeDisruptions.map((d) => d.road_segment_id));

  const selectedRouteSegments = selectedDelivery?.active_route?.road_segment_ids_json || [];
  const midpointSeg =
    selectedRouteSegments.find((s) => !blockedSegIds.has(s)) || null;

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 h-[calc(100vh-132px)] min-h-[600px]">
      {/* Interactive Tactical Map */}
      <div className="xl:col-span-9 cmd-surface rounded-lg overflow-hidden flex flex-col relative">
        {/* Top Map HUD Bar */}
        <div className="px-3.5 py-2.5 border-b border-white/[0.08] bg-[#090c12]/90 flex flex-wrap items-center justify-between gap-2 text-xs z-10">
          <div className="flex items-center gap-2 font-semibold text-slate-100">
            <Navigation className="w-4 h-4 text-sky-400" strokeWidth={1.75} />
            <span>Tactical Operations Map : Hyderabad Flood Corridor</span>
            <span className="font-mono text-[10px] px-2 py-0.5 rounded-md bg-white/[0.05] text-slate-400 border border-white/10">
              17.3950 N, 78.4450 E
            </span>
          </div>
          <div className="flex items-center gap-4 text-[11px]">
            <label className="flex items-center gap-1.5 cursor-pointer text-slate-300">
              <input
                type="checkbox"
                checked={showRoadNetwork}
                onChange={(e) => setShowRoadNetwork(e.target.checked)}
                className="accent-sky-400"
              />
              <Layers className="w-3.5 h-3.5 text-slate-400" /> Arterial Graph ({roadSegments.length})
            </label>
            <label className="flex items-center gap-1.5 cursor-pointer text-slate-300">
              <input
                type="checkbox"
                checked={showSuppliers}
                onChange={(e) => setShowSuppliers(e.target.checked)}
                className="accent-sky-400"
              />
              Suppliers ({suppliers.length})
            </label>
          </div>
        </div>

        <div className="flex-1 relative" role="region" aria-label="Interactive Hyderabad flood operations map">
          <MapContainer
            center={[17.395, 78.445]}
            zoom={11}
            className="w-full h-full"
            scrollWheelZoom={true}
          >
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
              url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
            />

            {/* Base Road Network Graph */}
            {showRoadNetwork &&
              roadSegments.map((seg) => {
                const blocked = blockedSegIds.has(seg.segment_id);
                return (
                  <Polyline
                    key={seg.segment_id}
                    positions={seg.geometry as [number, number][]}
                    pathOptions={{
                      color: blocked ? "#ef4444" : "#334155",
                      weight: blocked ? 5 : 2,
                      opacity: blocked ? 0.95 : 0.45,
                      dashArray: blocked ? "6 6" : undefined,
                    }}
                  >
                    <Popup>
                      <div className="text-xs space-y-1.5">
                        <div className="font-semibold text-white">{seg.road_name}</div>
                        <div className="font-mono text-[10px] text-slate-400">
                          {seg.segment_id} | {seg.length_km} km
                        </div>
                        <div className="text-slate-300">
                          {seg.from_node} to {seg.to_node}
                        </div>
                        {!blocked ? (
                          <button
                            onClick={() => onTriggerDisruptionOnSegment(seg.segment_id)}
                            className="mt-1 px-2.5 py-1 rounded-md bg-red-500 hover:bg-red-400 text-white text-[11px] font-semibold w-full"
                          >
                            Disrupt This Road &amp; Replan
                          </button>
                        ) : (
                          <div className="text-red-400 font-mono font-bold">CORRIDOR BLOCKED</div>
                        )}
                      </div>
                    </Popup>
                  </Polyline>
                );
              })}

            {/* Affected Hazard Zones */}
            {zones.map((z) => {
              const color = z.severity === "CRITICAL" ? "#ef4444" : "#f59e0b";
              return (
                <React.Fragment key={z.id}>
                  <Circle
                    center={[z.center_lat, z.center_lng]}
                    radius={z.radius_km * 1000}
                    pathOptions={{
                      color,
                      fillColor: color,
                      fillOpacity: 0.14,
                      weight: 1.5,
                      dashArray: "4 4",
                    }}
                  >
                    <Popup>
                      <div className="text-xs space-y-1">
                        <div className="font-semibold text-white">{z.name}</div>
                        <div className="font-mono text-[10px] text-amber-300">
                          {z.code} | {z.zone_type} | {z.severity}
                        </div>
                        <div>Affected population: {z.population_affected.toLocaleString()}</div>
                      </div>
                    </Popup>
                  </Circle>
                  {z.polygon_geojson && z.polygon_geojson.length >= 3 && (
                    <Polygon
                      positions={z.polygon_geojson as [number, number][]}
                      pathOptions={{ color, fillOpacity: 0.08, weight: 1 }}
                    />
                  )}
                </React.Fragment>
              );
            })}

            {/* Active Delivery Routes */}
            {deliveries.map((del) => {
              if (!del.active_route || del.status === "CANCELLED") return null;
              const isSelected = selectedDelivery?.id === del.id;
              const color =
                del.status === "COMPLETED"
                  ? "#10b981"
                  : del.status === "REROUTED"
                  ? "#f59e0b"
                  : del.status === "IN_TRANSIT"
                  ? "#38bdf8"
                  : "#94a3b8";

              return (
                <Polyline
                  key={`route-${del.id}-v${del.active_route.version}`}
                  positions={del.active_route.waypoints_json as [number, number][]}
                  pathOptions={{
                    color,
                    weight: isSelected ? 5.5 : 3.5,
                    opacity: del.status === "COMPLETED" ? 0.45 : 0.95,
                    dashArray: del.status === "PENDING_APPROVAL" ? "7 6" : undefined,
                  }}
                  eventHandlers={{
                    click: () => setSelectedDeliveryId(del.id),
                  }}
                >
                  <Popup>
                    <div className="text-xs space-y-1 max-w-xs">
                      <div className="font-semibold text-sky-300 font-mono">
                        {del.order_code} (Route v{del.active_route.version})
                      </div>
                      <div className="text-white">
                        {del.warehouse_code} to {del.destination_name}
                      </div>
                      <div className="font-mono text-[11px] tabular-nums">
                        {del.active_route.distance_km} km | ETA {del.eta_minutes} min | Risk:{" "}
                        {del.active_route.risk_level} ({del.active_route.risk_score})
                      </div>
                      <div className="text-[10px] text-slate-400">
                        Provider: {del.active_route.routing_provider}
                      </div>
                      <div className="text-[10px] text-amber-300/90">
                        {del.active_route.advisory_note}
                      </div>
                    </div>
                  </Popup>
                </Polyline>
              );
            })}

            {/* Suppliers */}
            {showSuppliers &&
              suppliers.map((sup) => (
                <Marker
                  key={`sup-${sup.id}`}
                  position={[sup.latitude, sup.longitude]}
                  icon={makeDivIcon(sup.code, "#1e293b", "#94a3b8", "square")}
                >
                  <Popup>
                    <div className="text-xs space-y-1">
                      <div className="font-semibold text-slate-100">{sup.name}</div>
                      <div className="text-slate-400">{sup.location_name}</div>
                      <div className="text-[11px] text-sky-300">
                        Categories: {sup.supply_categories.join(", ")}
                      </div>
                    </div>
                  </Popup>
                </Marker>
              ))}

            {/* Warehouses */}
            {warehouses.map((wh) => {
              const totalAvail = wh.inventory_items.reduce((s, i) => s + i.available_quantity, 0);
              return (
                <Marker
                  key={`wh-${wh.id}`}
                  position={[wh.latitude, wh.longitude]}
                  icon={makeDivIcon(`WH ${wh.code}`, "#0c4a6e", "#38bdf8", "square")}
                >
                  <Popup>
                    <div className="text-xs space-y-1">
                      <div className="font-semibold text-sky-300">
                        {wh.code}: {wh.name}
                      </div>
                      <div>{wh.location_name}</div>
                      <div className="font-mono text-[11px] tabular-nums">
                        Available Stock: {totalAvail.toLocaleString()} units
                      </div>
                    </div>
                  </Popup>
                </Marker>
              );
            })}

            {/* Emergency Request Destinations */}
            {requests.map((req) => (
              <Marker
                key={`req-${req.id}`}
                position={[req.latitude, req.longitude]}
                icon={makeDivIcon(
                  req.request_code,
                  req.urgency === "CRITICAL" ? "#7f1d1d" : "#78350f",
                  req.urgency === "CRITICAL" ? "#f87171" : "#fbbf24",
                  "circle",
                  req.urgency === "CRITICAL" && req.status !== "DELIVERED"
                )}
              >
                <Popup>
                  <div className="text-xs space-y-1">
                    <div className="font-semibold text-white">
                      {req.request_code}: {req.location_name}
                    </div>
                    <div>
                      {req.supply_category.replace(/_/g, " ")}: {req.quantity_allocated}/
                      {req.quantity_requested} units
                    </div>
                    <div className="text-[11px] text-slate-400 font-mono">
                      Pop: {req.population_affected.toLocaleString()} | Score: {req.priority_score}
                    </div>
                  </div>
                </Popup>
              </Marker>
            ))}

            {/* Road Disruption Markers */}
            {activeDisruptions.map((dis) => (
              <Marker
                key={`dis-${dis.id}`}
                position={[dis.latitude, dis.longitude]}
                icon={makeDivIcon(`X ${dis.code}`, "#7f1d1d", "#ef4444", "circle", true)}
              >
                <Popup>
                  <div className="text-xs space-y-1">
                    <div className="font-semibold text-red-300">
                      {dis.code}: {dis.road_name}
                    </div>
                    <div className="font-mono text-[10px]">{dis.disruption_type}</div>
                    <div className="text-[11px] text-slate-300">{dis.description}</div>
                  </div>
                </Popup>
              </Marker>
            ))}

            {/* Fleet Vehicles (Simulated GPS) */}
            {vehicles.map((v) => (
              <Marker
                key={`veh-${v.id}`}
                position={[v.current_lat, v.current_lng]}
                icon={makeDivIcon(
                  `UNIT ${v.vehicle_code}`,
                  v.status === "EN_ROUTE" ? "#064e3b" : v.status === "ASSIGNED" ? "#0c4a6e" : "#111827",
                  v.status === "EN_ROUTE" ? "#34d399" : v.status === "ASSIGNED" ? "#38bdf8" : "#64748b",
                  "circle"
                )}
              >
                <Popup>
                  <div className="text-xs space-y-1">
                    <div className="font-semibold text-emerald-300">
                      {v.vehicle_code}: {v.name}
                    </div>
                    <div>
                      Category: {v.category} | Capacity: {v.capacity_units}u
                    </div>
                    <div className="font-mono text-[10px] text-slate-300">
                      Source: {v.gps_source} ({v.current_lat.toFixed(4)}, {v.current_lng.toFixed(4)})
                    </div>
                    {v.assigned_destination && (
                      <div>
                        Target: {v.assigned_destination} (ETA {v.eta_minutes}m)
                      </div>
                    )}
                  </div>
                </Popup>
              </Marker>
            ))}
          </MapContainer>

          {/* Translucent Floating Legend */}
          <div className="absolute bottom-3 left-3 z-[400] bg-[#090c12]/92 border border-white/10 rounded-lg p-3 text-[11px] space-y-2 backdrop-blur-md shadow-xl">
            <div className="font-mono font-semibold text-slate-300 uppercase tracking-wider text-[10px]">
              Tactical Legend
            </div>
            <div className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-slate-300">
              <span className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-sm bg-sky-700 border border-sky-400" /> Warehouse
              </span>
              <span className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-sm bg-slate-800 border border-slate-400" /> Supplier
              </span>
              <span className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-red-800 border border-red-400" /> Critical Request
              </span>
              <span className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-800 border border-emerald-400" /> Fleet (Sim GPS)
              </span>
              <span className="flex items-center gap-1.5">
                <span className="w-4 h-0.5 bg-sky-400" /> Active Route
              </span>
              <span className="flex items-center gap-1.5">
                <span className="w-4 h-0.5 bg-amber-400" /> Rerouted Detour
              </span>
              <span className="flex items-center gap-1.5">
                <span className="w-4 h-0.5 bg-red-500" /> Closed Road
              </span>
              <span className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-red-500/30 border border-red-500" /> Flood Zone
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Right Route & Disruption Inspector */}
      <div className="xl:col-span-3 cmd-surface rounded-lg p-3.5 flex flex-col gap-3 overflow-y-auto">
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-200 flex items-center gap-1.5">
            <ShieldAlert className="w-4 h-4 text-sky-400" strokeWidth={1.75} /> Route &amp; Corridor Inspector
          </h3>
          <p className="text-[11px] text-slate-400 mt-1 leading-relaxed">
            Select a relief order to inspect road segments and risk score, or click any road on the map to inject a closure.
          </p>
        </div>

        <div className="space-y-2">
          <div className="text-[10px] font-mono font-semibold text-slate-400 uppercase tracking-wider">
            Delivery Corridors ({deliveries.length})
          </div>
          {deliveries.length === 0 ? (
            <div className="text-xs text-slate-500 border border-dashed border-white/10 rounded-md p-4 text-center">
              No active routes yet.
            </div>
          ) : (
            deliveries.map((del) => (
              <button
                key={del.id}
                onClick={() => setSelectedDeliveryId(del.id)}
                className={`w-full text-left p-2.5 rounded-md border text-xs transition-colors ${
                  selectedDelivery?.id === del.id
                    ? "bg-sky-500/12 border-sky-400/40"
                    : "cmd-inset hover:border-white/20"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono font-bold text-sky-300">{del.order_code}</span>
                  <StatusBadge value={del.status} />
                </div>
                <div className="text-slate-100 mt-1 truncate font-medium">
                  {del.warehouse_code} to {del.destination_name}
                </div>
                {del.active_route && (
                  <div className="text-[10px] font-mono tabular-nums text-slate-400 mt-1.5 flex items-center justify-between">
                    <span>
                      v{del.active_route.version} | {del.active_route.distance_km}km | {del.eta_minutes}m
                    </span>
                    <StatusBadge value={del.active_route.risk_level} />
                  </div>
                )}
              </button>
            ))
          )}
        </div>

        {selectedDelivery?.active_route && (
          <div className="cmd-inset rounded-md p-3 text-xs space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="font-mono font-bold text-white">
                {selectedDelivery.active_route.route_code}
              </span>
              <span className="font-mono text-[10px] text-sky-300">
                Risk {selectedDelivery.active_route.risk_score}/100
              </span>
            </div>

            <div className="text-[11px] text-slate-400 space-y-1">
              <div>
                Engine:{" "}
                <span className="font-mono text-sky-300">
                  {selectedDelivery.active_route.routing_provider}
                </span>
              </div>
              <div>
                Segments:{" "}
                <span className="font-mono text-slate-200 break-all">
                  {selectedDelivery.active_route.road_segment_ids_json.join(" -> ") || "OSRM Arterial Path"}
                </span>
              </div>
              <div>
                Hazards:{" "}
                <span className="text-amber-300">
                  {selectedDelivery.active_route.hazards_encountered_json.length > 0
                    ? selectedDelivery.active_route.hazards_encountered_json.join(", ")
                    : "None intersected"}
                </span>
              </div>
            </div>

            {midpointSeg && selectedDelivery.status !== "COMPLETED" && (
              <button
                onClick={() => onTriggerDisruptionOnSegment(midpointSeg)}
                className="w-full py-1.5 px-2.5 rounded-md bg-red-500/20 hover:bg-red-500/35 border border-red-500/40 text-red-200 text-[11px] font-semibold flex items-center justify-center gap-1.5 transition-colors"
              >
                <Zap className="w-3.5 h-3.5" /> Disrupt {midpointSeg} &amp; Replan
              </button>
            )}

            <p className="text-[10px] text-amber-300/80 border-t border-white/[0.08] pt-2 leading-relaxed">
              {selectedDelivery.active_route.advisory_note}
            </p>
          </div>
        )}

        <div className="space-y-1.5">
          <div className="text-[10px] font-mono font-semibold text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
            <AlertTriangle className="w-3.5 h-3.5 text-red-400" /> Active Road Closures ({activeDisruptions.length})
          </div>
          {activeDisruptions.map((dis) => (
            <div
              key={dis.id}
              className="bg-red-950/25 border border-red-500/35 rounded-md p-2.5 text-[11px]"
            >
              <div className="font-semibold text-red-200">{dis.road_name}</div>
              <div className="font-mono text-[10px] text-red-400 mt-0.5">{dis.road_segment_id}</div>
            </div>
          ))}
        </div>

        {/* Keyboard-accessible Corridor Disruption Selector */}
        <div className="cmd-inset rounded-md p-2.5 space-y-2 border-t border-white/[0.08]">
          <label
            htmlFor="corridor-disrupt-select"
            className="block text-[10px] font-mono uppercase tracking-wider text-slate-400"
          >
            Target Specific Hyderabad Corridor
          </label>
          <select
            id="corridor-disrupt-select"
            value={manualSegmentId || roadSegments[0]?.segment_id || ""}
            onChange={(e) => setManualSegmentId(e.target.value)}
            className="w-full bg-[#07090e] border border-white/15 rounded-md px-2 py-1.5 text-[11px] text-slate-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
          >
            {roadSegments
              .filter((seg) => !blockedSegIds.has(seg.segment_id))
              .map((seg) => (
                <option key={seg.segment_id} value={seg.segment_id}>
                  {seg.road_name} ({seg.segment_id})
                </option>
              ))}
          </select>
          <button
            onClick={() => {
              const target = manualSegmentId || roadSegments.find((s) => !blockedSegIds.has(s.segment_id))?.segment_id;
              if (target) onTriggerDisruptionOnSegment(target);
            }}
            disabled={!roadSegments.some((s) => !blockedSegIds.has(s.segment_id))}
            className="w-full py-1.5 px-2.5 rounded-md bg-red-500/20 hover:bg-red-500/35 disabled:opacity-40 border border-red-500/40 text-red-200 text-[11px] font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 transition-colors"
          >
            Disrupt Selected Corridor
          </button>
        </div>
      </div>
    </div>
  );
};
