import React, { useState } from "react";
import { motion } from "motion/react";
import { AlertTriangle, Check, Pencil, PlusCircle, RefreshCw, X } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import type { EmergencyRequest, SeverityLevel, SupplyCategory } from "../types";

interface EmergencyRequestsProps {
  requests: EmergencyRequest[];
  onCreateRequest: (payload: {
    location_name: string;
    latitude: number;
    longitude: number;
    supply_category: SupplyCategory;
    quantity_requested: number;
    population_affected: number;
    urgency: SeverityLevel;
    auto_coordinate: boolean;
  }) => Promise<void>;
  onUpdateRequest: (
    id: number,
    payload: {
      urgency?: SeverityLevel;
      quantity_requested?: number;
      population_affected?: number;
    }
  ) => Promise<void>;
  onReprioritise: () => void;
  busyAction: string | null;
}

const PRESET_LOCATIONS = [
  { name: "Dilsukhnagar Relief Camp", lat: 17.3688, lng: 78.5247 },
  { name: "Secunderabad Parade Ground Hub", lat: 17.4399, lng: 78.4983 },
  { name: "Gachibowli Stadium Shelter", lat: 17.4401, lng: 78.3489 },
  { name: "Mehdipatnam Relief Centre", lat: 17.3958, lng: 78.4400 },
  { name: "Aramghar Attapur Camp", lat: 17.3302, lng: 78.4312 },
];

export const EmergencyRequests: React.FC<EmergencyRequestsProps> = ({
  requests,
  onCreateRequest,
  onUpdateRequest,
  onReprioritise,
  busyAction,
}) => {
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editQty, setEditQty] = useState<number>(100);
  const [editPop, setEditPop] = useState<number>(500);
  const [editUrgency, setEditUrgency] = useState<SeverityLevel>("HIGH");
  const [locationName, setLocationName] = useState("Dilsukhnagar Relief Camp");
  const [latitude, setLatitude] = useState(17.3688);
  const [longitude, setLongitude] = useState(78.5247);
  const [category, setCategory] = useState<SupplyCategory>("first_aid_kits");
  const [quantity, setQuantity] = useState(250);
  const [population, setPopulation] = useState(2200);
  const [urgency, setUrgency] = useState<SeverityLevel>("HIGH");
  const [autoCoordinate, setAutoCoordinate] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const handlePresetChange = (name: string) => {
    const found = PRESET_LOCATIONS.find((p) => p.name === name);
    if (found) {
      setLocationName(found.name);
      setLatitude(found.lat);
      setLongitude(found.lng);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await onCreateRequest({
        location_name: locationName,
        latitude,
        longitude,
        supply_category: category,
        quantity_requested: quantity,
        population_affected: population,
        urgency,
        auto_coordinate: autoCoordinate,
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
      <div className="xl:col-span-4 cmd-surface rounded-lg p-4">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-3 flex items-center gap-2">
          <PlusCircle className="w-4 h-4 text-sky-400" strokeWidth={1.75} /> Submit Emergency Request
        </h2>

        <form onSubmit={handleSubmit} className="space-y-3 text-xs">
          <div className="space-y-1">
            <label htmlFor="req-preset" className="block text-[11px] font-medium text-slate-300">
              Hyderabad Sector Preset
            </label>
            <select
              id="req-preset"
              onChange={(e) => handlePresetChange(e.target.value)}
              value={locationName}
              className="w-full bg-[#07090e] border border-white/15 rounded-md px-2.5 py-2 text-slate-100 focus:outline-none focus:border-sky-400"
            >
              {PRESET_LOCATIONS.map((p) => (
                <option key={p.name} value={p.name}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1">
            <label htmlFor="req-loc" className="block text-[11px] font-medium text-slate-300">
              Shelter / Location Name
            </label>
            <input
              id="req-loc"
              type="text"
              required
              value={locationName}
              onChange={(e) => setLocationName(e.target.value)}
              className="w-full bg-[#07090e] border border-white/15 rounded-md px-2.5 py-2 text-white focus:outline-none focus:border-sky-400"
            />
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <div className="space-y-1">
              <label htmlFor="req-lat" className="block text-[11px] font-medium text-slate-300">
                Latitude
              </label>
              <input
                id="req-lat"
                type="number"
                step="0.0001"
                required
                value={latitude}
                onChange={(e) => setLatitude(parseFloat(e.target.value))}
                className="w-full bg-[#07090e] border border-white/15 rounded-md px-2.5 py-2 font-mono text-white focus:outline-none focus:border-sky-400"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="req-lng" className="block text-[11px] font-medium text-slate-300">
                Longitude
              </label>
              <input
                id="req-lng"
                type="number"
                step="0.0001"
                required
                value={longitude}
                onChange={(e) => setLongitude(parseFloat(e.target.value))}
                className="w-full bg-[#07090e] border border-white/15 rounded-md px-2.5 py-2 font-mono text-white focus:outline-none focus:border-sky-400"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <div className="space-y-1">
              <label htmlFor="req-cat" className="block text-[11px] font-medium text-slate-300">
                Supply Category
              </label>
              <select
                id="req-cat"
                value={category}
                onChange={(e) => setCategory(e.target.value as SupplyCategory)}
                className="w-full bg-[#07090e] border border-white/15 rounded-md px-2.5 py-2 text-slate-100 focus:outline-none focus:border-sky-400"
              >
                <option value="drinking_water">Drinking Water</option>
                <option value="food_packets">Food Packets</option>
                <option value="medicines">Medicines</option>
                <option value="first_aid_kits">First-Aid Kits</option>
                <option value="blankets">Blankets</option>
                <option value="emergency_equipment">Emergency Equipment</option>
              </select>
            </div>
            <div className="space-y-1">
              <label htmlFor="req-urg" className="block text-[11px] font-medium text-slate-300">
                Urgency Level
              </label>
              <select
                id="req-urg"
                value={urgency}
                onChange={(e) => setUrgency(e.target.value as SeverityLevel)}
                className="w-full bg-[#07090e] border border-white/15 rounded-md px-2.5 py-2 text-slate-100 focus:outline-none focus:border-sky-400"
              >
                <option value="CRITICAL">CRITICAL</option>
                <option value="HIGH">HIGH</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="LOW">LOW</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <div className="space-y-1">
              <label htmlFor="req-qty" className="block text-[11px] font-medium text-slate-300">
                Quantity Required
              </label>
              <input
                id="req-qty"
                type="number"
                min={1}
                max={50000}
                required
                value={quantity}
                onChange={(e) => setQuantity(parseInt(e.target.value || "1", 10))}
                className="w-full bg-[#07090e] border border-white/15 rounded-md px-2.5 py-2 font-mono text-white focus:outline-none focus:border-sky-400"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="req-pop" className="block text-[11px] font-medium text-slate-300">
                Population Affected
              </label>
              <input
                id="req-pop"
                type="number"
                min={1}
                required
                value={population}
                onChange={(e) => setPopulation(parseInt(e.target.value || "1", 10))}
                className="w-full bg-[#07090e] border border-white/15 rounded-md px-2.5 py-2 font-mono text-white focus:outline-none focus:border-sky-400"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-[11px] text-slate-300 cursor-pointer pt-1">
            <input
              type="checkbox"
              checked={autoCoordinate}
              onChange={(e) => setAutoCoordinate(e.target.checked)}
              className="accent-sky-400"
            />
            Immediately dispatch 6-agent LangGraph coordination swarm
          </label>

          <motion.button
            whileTap={{ scale: 0.98 }}
            type="submit"
            disabled={submitting || busyAction !== null}
            className="w-full py-2.5 rounded-md bg-sky-500 hover:bg-sky-400 disabled:opacity-50 text-slate-950 font-bold transition-colors"
          >
            {submitting ? "Coordinating Swarm..." : "Create Emergency Request"}
          </motion.button>
        </form>
      </div>

      <div className="xl:col-span-8 cmd-surface rounded-lg p-4">
        <div className="flex items-center justify-between gap-2 mb-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-400" strokeWidth={1.75} /> Prioritised Emergency Requests ({requests.length})
          </h2>
          <motion.button
            whileTap={{ scale: 0.98 }}
            onClick={onReprioritise}
            disabled={busyAction !== null}
            className="px-2.5 py-1.5 rounded-md bg-[#101520] hover:bg-[#171f30] border border-white/10 text-xs text-slate-200 flex items-center gap-1.5"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Re-evaluate Priorities
          </motion.button>
        </div>

        {requests.length === 0 ? (
          <div className="text-xs text-slate-500 py-12 text-center border border-dashed border-white/10 rounded-md">
            No emergency requests queued. Start the Flood Emergency Simulation or submit a request on the left.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-white/10 text-[11px] font-mono uppercase tracking-wider text-slate-400">
                  <th scope="col" className="py-2.5 pr-3">ID</th>
                  <th scope="col" className="py-2.5 pr-3">Location &amp; Demand Reasoning</th>
                  <th scope="col" className="py-2.5 pr-3">Supply</th>
                  <th scope="col" className="py-2.5 pr-3">Urgency</th>
                  <th scope="col" className="py-2.5 pr-3">Pop.</th>
                  <th scope="col" className="py-2.5 pr-3">Score</th>
                  <th scope="col" className="py-2.5 pr-3">Assigned</th>
                  <th scope="col" className="py-2.5 pr-3">Status</th>
                  <th scope="col" className="py-2.5 text-right">Edit</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.06] align-top tabular-nums">
                {requests.map((r) => {
                  const isEditing = editingId === r.id;
                  return (
                    <tr key={r.id} className="hover:bg-white/[0.02] transition-colors">
                      <td className="py-2.5 pr-3 font-mono font-bold text-sky-300">{r.request_code}</td>
                      <td className="py-2.5 pr-3">
                        <div className="text-white font-semibold">{r.location_name}</div>
                        {r.priority_reasoning && (
                          <div className="text-[10px] font-mono text-slate-400 mt-0.5 max-w-xs leading-relaxed">
                            {r.priority_reasoning}
                          </div>
                        )}
                      </td>
                      <td className="py-2.5 pr-3 font-mono">
                        <div>{r.supply_category.replace(/_/g, " ")}</div>
                        {isEditing ? (
                          <input
                            type="number"
                            aria-label={`Edit quantity for ${r.request_code}`}
                            min={Math.max(1, r.quantity_allocated)}
                            value={editQty}
                            onChange={(e) => setEditQty(Math.max(1, parseInt(e.target.value || "1", 10)))}
                            className="mt-1 w-20 bg-[#07090e] border border-sky-400 rounded px-1.5 py-0.5 text-xs text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                          />
                        ) : (
                          <div className="text-[11px] text-slate-400">
                            {r.quantity_allocated}/{r.quantity_requested}
                          </div>
                        )}
                      </td>
                      <td className="py-2.5 pr-3">
                        {isEditing ? (
                          <select
                            aria-label={`Edit urgency for ${r.request_code}`}
                            value={editUrgency}
                            onChange={(e) => setEditUrgency(e.target.value as SeverityLevel)}
                            className="bg-[#07090e] border border-sky-400 rounded px-1.5 py-0.5 text-xs text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                          >
                            <option value="CRITICAL">CRITICAL</option>
                            <option value="HIGH">HIGH</option>
                            <option value="MEDIUM">MEDIUM</option>
                            <option value="LOW">LOW</option>
                          </select>
                        ) : (
                          <StatusBadge value={r.urgency} />
                        )}
                      </td>
                      <td className="py-2.5 pr-3 font-mono">
                        {isEditing ? (
                          <input
                            type="number"
                            aria-label={`Edit affected population for ${r.request_code}`}
                            min={1}
                            value={editPop}
                            onChange={(e) => setEditPop(Math.max(1, parseInt(e.target.value || "1", 10)))}
                            className="w-20 bg-[#07090e] border border-sky-400 rounded px-1.5 py-0.5 text-xs text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                          />
                        ) : (
                          r.population_affected.toLocaleString()
                        )}
                      </td>
                      <td className="py-2.5 pr-3 font-mono font-bold text-amber-300">
                        {r.priority_score}
                      </td>
                      <td className="py-2.5 pr-3 font-mono text-[11px] text-slate-300">
                        <div>WH: {r.assigned_warehouse || "Pending"}</div>
                        <div>UNIT: {r.assigned_vehicle || "Pending"}</div>
                      </td>
                      <td className="py-2.5 pr-3">
                        <StatusBadge value={r.status} />
                      </td>
                      <td className="py-2.5 text-right">
                        {isEditing ? (
                          <div className="inline-flex items-center gap-1">
                            <button
                              onClick={async () => {
                                await onUpdateRequest(r.id, {
                                  urgency: editUrgency,
                                  quantity_requested: editQty,
                                  population_affected: editPop,
                                });
                                setEditingId(null);
                              }}
                              aria-label={`Save changes for ${r.request_code}`}
                              className="p-1 rounded bg-emerald-500 text-slate-950 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                              title="Save changes"
                            >
                              <Check className="w-3.5 h-3.5" />
                            </button>
                            <button
                              onClick={() => setEditingId(null)}
                              aria-label={`Cancel editing ${r.request_code}`}
                              className="p-1 rounded bg-[#07090e] border border-white/15 text-slate-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                              title="Cancel"
                            >
                              <X className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        ) : (
                          <button
                            onClick={() => {
                              setEditingId(r.id);
                              setEditQty(r.quantity_requested);
                              setEditPop(r.population_affected);
                              setEditUrgency(r.urgency);
                            }}
                            className="px-2 py-1 rounded bg-[#07090e] border border-white/10 hover:border-sky-400/50 text-sky-300 inline-flex items-center gap-1"
                            title="Edit request"
                          >
                            <Pencil className="w-3 h-3" /> Edit
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
