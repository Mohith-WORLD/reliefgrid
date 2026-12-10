import React from "react";
import { motion } from "motion/react";
import { MapPin, Pause, Play, StepForward, Truck } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import type { DashboardStats, Delivery, Vehicle } from "../types";

interface FleetOperationsProps {
  vehicles: Vehicle[];
  deliveries: Delivery[];
  stats: DashboardStats | null;
  onPauseSim: () => void;
  onResumeSim: () => void;
  onStepSim: () => void;
  onOpenMap: () => void;
}

export const FleetOperations: React.FC<FleetOperationsProps> = ({
  vehicles,
  deliveries,
  stats,
  onPauseSim,
  onResumeSim,
  onStepSim,
  onOpenMap,
}) => {
  return (
    <div className="space-y-4">
      <div className="cmd-surface rounded-lg p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-bold text-white flex items-center gap-2">
            <Truck className="w-4 h-4 text-sky-400" strokeWidth={1.75} /> Fleet Operations &amp; Simulated GPS Playback
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Vehicle telemetry uses explicit <span className="font-mono text-slate-200">simulated_gps</span>{" "}
            polyline interpolation along Hyderabad road corridors (clearly separated from live hardware GPS).
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs">
          {stats?.simulation_running && !stats.simulation_paused ? (
            <motion.button
              whileTap={{ scale: 0.98 }}
              onClick={onPauseSim}
              className="px-3 py-1.5 rounded-md bg-[#101520] hover:bg-[#171f30] border border-white/10 text-slate-200 flex items-center gap-1.5"
            >
              <Pause className="w-3.5 h-3.5" /> Pause Playback
            </motion.button>
          ) : (
            <motion.button
              whileTap={{ scale: 0.98 }}
              onClick={onResumeSim}
              disabled={!stats?.simulation_running}
              className="px-3 py-1.5 rounded-md bg-sky-500 hover:bg-sky-400 disabled:opacity-40 text-slate-950 font-bold flex items-center gap-1.5"
            >
              <Play className="w-3.5 h-3.5" /> Resume Playback
            </motion.button>
          )}
          <motion.button
            whileTap={{ scale: 0.98 }}
            onClick={onStepSim}
            className="px-3 py-1.5 rounded-md bg-[#101520] hover:bg-[#171f30] border border-white/10 text-slate-200 flex items-center gap-1.5"
          >
            <StepForward className="w-3.5 h-3.5" /> Step Tick
          </motion.button>
          <motion.button
            whileTap={{ scale: 0.98 }}
            onClick={onOpenMap}
            className="px-3 py-1.5 rounded-md bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold flex items-center gap-1.5"
          >
            <MapPin className="w-3.5 h-3.5" /> Track on Map
          </motion.button>
        </div>
      </div>

      <div className="cmd-surface rounded-lg p-4 overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-white/10 text-[11px] font-mono uppercase tracking-wider text-slate-400">
              <th scope="col" className="py-2.5 pr-3">Unit ID</th>
              <th scope="col" className="py-2.5 pr-3">Vehicle &amp; Category</th>
              <th scope="col" className="py-2.5 pr-3">Capacity</th>
              <th scope="col" className="py-2.5 pr-3">Current Position</th>
              <th scope="col" className="py-2.5 pr-3">Status</th>
              <th scope="col" className="py-2.5 pr-3">Assigned Destination</th>
              <th scope="col" className="py-2.5 pr-3">Mission Progress</th>
              <th scope="col" className="py-2.5 text-right">ETA</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/[0.06] tabular-nums">
            {vehicles.map((v) => {
              const del = deliveries.find((d) => d.id === v.current_delivery_id);
              return (
                <tr key={v.id} className="hover:bg-white/[0.02] transition-colors">
                  <td className="py-3 pr-3 font-mono font-bold text-sky-300">{v.vehicle_code}</td>
                  <td className="py-3 pr-3">
                    <div className="text-white font-semibold">{v.name}</div>
                    <div className="text-[10px] font-mono text-slate-400 mt-0.5">
                      {v.category.replace(/_/g, " ")} | {v.speed_kmh} km/h
                    </div>
                  </td>
                  <td className="py-3 pr-3 font-mono">{v.capacity_units} u</td>
                  <td className="py-3 pr-3">
                    <div className="font-mono text-[11px] text-slate-200">
                      {v.current_lat.toFixed(4)}, {v.current_lng.toFixed(4)}
                    </div>
                    <StatusBadge value={v.gps_source} className="mt-1" />
                  </td>
                  <td className="py-3 pr-3">
                    <StatusBadge value={v.status} />
                  </td>
                  <td className="py-3 pr-3 text-slate-200">
                    {v.assigned_destination || <span className="text-slate-500">Standby at depot</span>}
                  </td>
                  <td className="py-3 pr-3">
                    {v.delivery_status ? (
                      <div className="space-y-1.5 min-w-[140px]">
                        <div className="flex items-center justify-between gap-2">
                          <StatusBadge value={v.delivery_status} />
                          {del && (
                            <span className="text-[10px] font-mono text-slate-400">
                              {del.order_code} ({del.progress_pct}%)
                            </span>
                          )}
                        </div>
                        {del && (
                          <div className="w-full h-1 bg-white/[0.06] rounded-full overflow-hidden">
                            <div
                              className="h-full bg-sky-400 transition-all duration-300"
                              style={{ width: `${del.progress_pct}%` }}
                            />
                          </div>
                        )}
                      </div>
                    ) : (
                      <span className="text-slate-500">Unassigned</span>
                    )}
                  </td>
                  <td className="py-3 text-right font-mono">
                    {v.eta_minutes !== null && v.eta_minutes !== undefined ? `${v.eta_minutes} min` : "Standby"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
};
