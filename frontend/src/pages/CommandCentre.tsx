import React from "react";
import { motion } from "motion/react";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  CloudRain,
  Package,
  Radio,
  ShieldAlert,
  Truck,
  XCircle,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { MetricCard } from "../components/MetricCard";
import { StatusBadge } from "../components/StatusBadge";
import type {
  DashboardStats,
  Delivery,
  Incident,
  InventoryItem,
  OperationalEvent,
  RoadDisruption,
} from "../types";

interface CommandCentreProps {
  stats: DashboardStats | null;
  incidents: Incident[];
  deliveries: Delivery[];
  inventory: InventoryItem[];
  disruptions: RoadDisruption[];
  events: OperationalEvent[];
  onApproveDelivery: (id: number, decision: "APPROVE" | "REJECT") => void;
  onNavigateMap: () => void;
  onNavigateAgents: () => void;
}

export const CommandCentre: React.FC<CommandCentreProps> = ({
  stats,
  incidents,
  deliveries,
  inventory,
  disruptions,
  events,
  onApproveDelivery,
  onNavigateMap,
  onNavigateAgents,
}) => {
  const categorySummary = React.useMemo(() => {
    const map: Record<string, { category: string; available: number; reserved: number }> = {};
    for (const item of inventory) {
      if (!map[item.supply_category]) {
        map[item.supply_category] = {
          category: item.supply_category.replace(/_/g, " "),
          available: 0,
          reserved: 0,
        };
      }
      map[item.supply_category].available += item.available_quantity;
      map[item.supply_category].reserved += item.reserved_quantity;
    }
    return Object.values(map);
  }, [inventory]);

  const weather = stats?.weather_status;
  const pendingApprovalList = deliveries.filter((d) => d.approval_status === "PENDING");
  const activeDeliveries = deliveries.filter((d) =>
    ["IN_TRANSIT", "REROUTED", "APPROVED"].includes(d.status)
  );
  const activeDisruptions = disruptions.filter((d) => d.is_active);

  const pipelineStages = [
    { label: "Incidents", count: stats?.active_emergencies ?? 0, active: (stats?.active_emergencies ?? 0) > 0 },
    { label: "Zones", count: stats?.affected_locations ?? 0, active: (stats?.affected_locations ?? 0) > 0 },
    { label: "Approval Gate", count: pendingApprovalList.length, active: pendingApprovalList.length > 0 },
    { label: "In Transit", count: activeDeliveries.length, active: activeDeliveries.length > 0 },
    { label: "Disruptions", count: activeDisruptions.length, active: activeDisruptions.length > 0 },
    { label: "Completed", count: stats?.completed_deliveries ?? 0, active: (stats?.completed_deliveries ?? 0) > 0 },
  ];

  return (
    <div className="space-y-4">
      {/* Live Operational Workflow Pipeline Strip */}
      <div className="cmd-surface rounded-lg px-4 py-2.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-xs font-semibold text-slate-200">
          <Radio className="w-4 h-4 text-sky-400" strokeWidth={1.75} />
          <span>Swarm Pipeline State</span>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-mono tabular-nums">
          {pipelineStages.map((stage, idx) => (
            <React.Fragment key={stage.label}>
              <div
                className={`px-2.5 py-1 rounded-md border flex items-center gap-1.5 ${
                  stage.active
                    ? "bg-sky-500/12 border-sky-400/35 text-sky-200"
                    : "bg-[#07090e] border-white/[0.06] text-slate-500"
                }`}
              >
                <span>{stage.label}</span>
                <span className="font-bold text-white">{stage.count}</span>
              </div>
              {idx < pipelineStages.length - 1 && (
                <ArrowRight className="w-3 h-3 text-slate-600 hidden sm:block" />
              )}
            </React.Fragment>
          ))}
        </div>
      </div>

      {/* 8-Column Live Telemetry KPI Grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-8 gap-3">
        <MetricCard
          label="Active Emergencies"
          value={stats?.active_emergencies ?? 0}
          sublabel="Monitored incidents"
          accent={stats && stats.active_emergencies > 0 ? "red" : "default"}
          icon={<AlertTriangle className="w-3.5 h-3.5" />}
        />
        <MetricCard
          label="Affected Zones"
          value={stats?.affected_locations ?? 0}
          sublabel="Hazard polygons"
          accent={stats && stats.affected_locations > 0 ? "amber" : "default"}
        />
        <MetricCard
          label="Pending Requests"
          value={stats?.pending_requests ?? 0}
          sublabel="Awaiting completion"
          accent={stats && stats.pending_requests > 0 ? "amber" : "default"}
        />
        <MetricCard
          label="Available Stock"
          value={(stats?.total_available_supplies ?? 0).toLocaleString()}
          sublabel={`${(stats?.total_reserved_supplies ?? 0).toLocaleString()} reserved`}
          accent="sky"
          icon={<Package className="w-3.5 h-3.5" />}
        />
        <MetricCard
          label="Active Fleet"
          value={`${stats?.active_vehicles ?? 0}/${stats?.total_vehicles ?? 0}`}
          sublabel="Simulated GPS units"
          accent="sky"
          icon={<Truck className="w-3.5 h-3.5" />}
        />
        <MetricCard
          label="Active Orders"
          value={stats?.active_deliveries ?? 0}
          sublabel={`${stats?.pending_approval_deliveries ?? 0} pending approval`}
          accent="sky"
        />
        <MetricCard
          label="Delivered"
          value={stats?.completed_deliveries ?? 0}
          sublabel="Completed dispatches"
          accent="green"
          icon={<CheckCircle2 className="w-3.5 h-3.5" />}
        />
        <MetricCard
          label="Avg Est. ETA"
          value={`${stats?.average_eta_minutes ?? 0}m`}
          sublabel={`${stats?.active_disruptions ?? 0} road disruption(s)`}
          accent={stats && stats.active_disruptions > 0 ? "red" : "default"}
          icon={<Clock className="w-3.5 h-3.5" />}
        />
      </div>

      {/* Atmospheric Telemetry + Incident & Road Closure Overview */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="cmd-surface rounded-lg p-4 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300 flex items-center gap-2">
                <CloudRain className="w-4 h-4 text-sky-400" strokeWidth={1.75} /> Hyderabad Atmospheric Feed
              </h2>
              <StatusBadge value={weather?.source || "open_meteo_live"} />
            </div>
            {weather ? (
              <div className="space-y-3 text-xs">
                <div className="flex items-baseline justify-between">
                  <span className="text-xl font-bold text-white tracking-tight">{weather.condition}</span>
                  <span className="font-mono text-lg text-sky-300 tabular-nums">{weather.temperature_c}°C</span>
                </div>
                <div className="grid grid-cols-3 gap-2 font-mono text-[11px] cmd-inset p-2.5 rounded-md tabular-nums">
                  <div>
                    <span className="text-slate-500 block text-[10px]">PRECIP</span>
                    <span className="text-slate-100 font-semibold">{weather.precipitation_mm} mm</span>
                  </div>
                  <div>
                    <span className="text-slate-500 block text-[10px]">WIND</span>
                    <span className="text-slate-100 font-semibold">{weather.wind_speed_kmh} km/h</span>
                  </div>
                  <div>
                    <span className="text-slate-500 block text-[10px]">ATM RISK</span>
                    <span className="text-amber-300 font-semibold">{weather.atmospheric_risk}</span>
                  </div>
                </div>
                <p className="text-[11px] text-slate-400 leading-relaxed">{weather.advisory}</p>
              </div>
            ) : (
              <p className="text-xs text-slate-400 leading-relaxed">
                Start the Flood Emergency Simulation to pull live Open-Meteo telemetry for Hyderabad.
              </p>
            )}
          </div>
        </div>

        <div className="cmd-surface rounded-lg p-4 lg:col-span-2">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300 flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-red-400" strokeWidth={1.75} /> Active Incidents &amp; Road Closures
            </h2>
            <div className="flex gap-3 text-xs">
              <button
                onClick={onNavigateMap}
                className="text-sky-400 hover:text-sky-300 font-medium flex items-center gap-1"
              >
                Live Map <ArrowRight className="w-3 h-3" />
              </button>
              <button
                onClick={onNavigateAgents}
                className="text-sky-400 hover:text-sky-300 font-medium flex items-center gap-1"
              >
                Swarm Telemetry <ArrowRight className="w-3 h-3" />
              </button>
            </div>
          </div>

          {incidents.length === 0 && activeDisruptions.length === 0 ? (
            <div className="text-xs text-slate-400 py-8 text-center border border-dashed border-white/10 rounded-md">
              No active incidents. Trigger{" "}
              <strong className="text-sky-300">START FLOOD EMERGENCY SIMULATION</strong> in the command bar to launch the Hyderabad response swarm.
            </div>
          ) : (
            <div className="space-y-2 max-h-44 overflow-y-auto pr-1">
              {incidents.map((inc) => (
                <div
                  key={inc.id}
                  className="cmd-inset rounded-md p-3 flex items-start justify-between gap-3 text-xs"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-sky-300 font-bold">{inc.code}</span>
                      <span className="font-semibold text-white">{inc.title}</span>
                      {inc.is_simulated && <StatusBadge value="SIMULATED" />}
                    </div>
                    <p className="text-[11px] text-slate-400 mt-1 leading-relaxed">{inc.hazard_notes}</p>
                  </div>
                  <StatusBadge value={inc.severity} />
                </div>
              ))}
              {activeDisruptions.map((dis) => (
                <div
                  key={dis.id}
                  className="bg-red-950/20 border border-red-500/35 rounded-md p-3 flex items-start justify-between gap-3 text-xs"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-red-300 font-bold">{dis.code}</span>
                      <span className="font-semibold text-red-100">CLOSED: {dis.road_name}</span>
                    </div>
                    <p className="text-[11px] text-red-200/80 mt-0.5">{dis.description}</p>
                  </div>
                  <StatusBadge value={dis.severity} />
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Mission Control Orders + Supply Matrix & Events */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <div className="cmd-surface rounded-lg p-4 xl:col-span-7">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
              Relief Order Dispatch &amp; Human Approval Queue
            </h2>
            <span className="text-[11px] font-mono tabular-nums text-slate-400">
              {pendingApprovalList.length} pending / {activeDeliveries.length} active
            </span>
          </div>

          {deliveries.length === 0 ? (
            <div className="text-xs text-slate-400 py-12 text-center border border-dashed border-white/10 rounded-md">
              No relief orders coordinated yet.
            </div>
          ) : (
            <div className="space-y-2.5 max-h-[370px] overflow-y-auto pr-1">
              {deliveries.map((del) => (
                <motion.div
                  layout
                  key={del.id}
                  className="cmd-inset rounded-md p-3 text-xs space-y-2 hover:border-white/15 transition-colors"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="font-mono font-bold text-sky-300">{del.order_code}</span>
                      <span className="text-white font-semibold">
                        {del.warehouse_code} <ArrowRight className="w-3 h-3 inline text-slate-500 mx-0.5" />{" "}
                        {del.destination_name}
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <StatusBadge value={del.status} />
                      {del.active_route && (
                        <span className="font-mono text-[10px] tabular-nums text-slate-300 px-2 py-0.5 bg-[#101520] border border-white/10 rounded-md">
                          v{del.active_route.version} | {del.active_route.distance_km}km | {del.eta_minutes}m
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
                    <div>
                      Unit: <span className="text-slate-200 font-mono">{del.vehicle_code || "Unassigned"}</span>
                      {" | "}
                      Manifest:{" "}
                      <span className="text-slate-200">
                        {del.items
                          .map((i) => `${i.supply_category.replace(/_/g, " ")} (${i.quantity_reserved})`)
                          .join(", ")}
                      </span>
                    </div>
                    <div className="font-mono tabular-nums text-slate-300">{del.progress_pct}%</div>
                  </div>

                  <div className="w-full h-1.5 bg-white/[0.06] rounded-full overflow-hidden">
                    <div
                      className={`h-full transition-all duration-500 ${
                        del.status === "COMPLETED"
                          ? "bg-emerald-400"
                          : del.status === "REROUTED"
                          ? "bg-amber-400"
                          : "bg-sky-400"
                      }`}
                      style={{ width: `${del.progress_pct}%` }}
                    />
                  </div>

                  {del.notes && <p className="text-[11px] text-slate-400">{del.notes}</p>}

                  {del.approval_status === "PENDING" && (
                    <div className="flex items-center gap-2 pt-1">
                      <motion.button
                        whileTap={{ scale: 0.98 }}
                        onClick={() => onApproveDelivery(del.id, "APPROVE")}
                        className="px-2.5 py-1 rounded-md bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold flex items-center gap-1 transition-colors"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" /> Approve Dispatch
                      </motion.button>
                      <motion.button
                        whileTap={{ scale: 0.98 }}
                        onClick={() => onApproveDelivery(del.id, "REJECT")}
                        className="px-2.5 py-1 rounded-md bg-red-500/20 hover:bg-red-500/35 border border-red-500/40 text-red-200 font-semibold flex items-center gap-1 transition-colors"
                      >
                        <XCircle className="w-3.5 h-3.5" /> Reject
                      </motion.button>
                    </div>
                  )}
                </motion.div>
              ))}
            </div>
          )}
        </div>

        <div className="space-y-4 xl:col-span-5">
          <div className="cmd-surface rounded-lg p-4">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-3">
              Regional Supply Reserve Matrix
            </h2>
            <div className="h-44">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={categorySummary} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                  <XAxis dataKey="category" tick={{ fill: "#94a3b8", fontSize: 10 }} axisLine={false} />
                  <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} axisLine={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0b0e14",
                      borderColor: "rgba(255,255,255,0.12)",
                      borderRadius: "8px",
                      fontSize: "11px",
                    }}
                  />
                  <Bar dataKey="available" name="Available" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="reserved" name="Reserved" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="cmd-surface rounded-lg p-4">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-2">
              Live Operational Audit Stream
            </h2>
            <div className="space-y-1.5 max-h-44 overflow-y-auto pr-1">
              {events.slice(0, 12).map((ev) => (
                <div
                  key={ev.id}
                  className="cmd-inset flex items-start justify-between gap-2 text-[11px] rounded-md px-2.5 py-2"
                >
                  <div>
                    <div className="font-semibold text-slate-200">{ev.title}</div>
                    <div className="text-slate-400 mt-0.5">{ev.description}</div>
                  </div>
                  <div className="flex flex-col items-end gap-1 shrink-0">
                    <StatusBadge value={ev.severity} />
                    <span className="text-[9px] font-mono text-slate-500">{ev.data_source}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
