import React from "react";

const TONE_MAP: Record<string, string> = {
  CRITICAL: "bg-red-500/12 text-red-300 border-red-500/35",
  HIGH: "bg-amber-500/12 text-amber-300 border-amber-500/35",
  WARNING: "bg-amber-500/12 text-amber-300 border-amber-500/35",
  MEDIUM: "bg-sky-500/12 text-sky-300 border-sky-500/35",
  MODERATE: "bg-amber-500/12 text-amber-300 border-amber-500/35",
  LOW: "bg-emerald-500/12 text-emerald-300 border-emerald-500/35",
  ACTIVE: "bg-red-500/12 text-red-300 border-red-500/35",
  OPERATIONAL: "bg-emerald-500/12 text-emerald-300 border-emerald-500/35",
  AVAILABLE: "bg-emerald-500/12 text-emerald-300 border-emerald-500/35",
  SUCCESS: "bg-emerald-500/12 text-emerald-300 border-emerald-500/35",
  DELIVERED: "bg-emerald-500/12 text-emerald-300 border-emerald-500/35",
  COMPLETED: "bg-emerald-500/12 text-emerald-300 border-emerald-500/35",
  APPROVED: "bg-emerald-500/12 text-emerald-300 border-emerald-500/35",
  IN_TRANSIT: "bg-sky-500/12 text-sky-300 border-sky-500/35",
  EN_ROUTE: "bg-sky-500/12 text-sky-300 border-sky-500/35",
  REROUTED: "bg-amber-500/12 text-amber-300 border-amber-500/35",
  PENDING_APPROVAL: "bg-amber-500/12 text-amber-300 border-amber-500/35",
  DISPATCH_PENDING_APPROVAL: "bg-amber-500/12 text-amber-300 border-amber-500/35",
  PENDING: "bg-white/[0.04] text-slate-300 border-white/15",
  ASSIGNED: "bg-sky-500/12 text-sky-200 border-sky-500/30",
  SIMULATED: "bg-slate-500/15 text-slate-300 border-slate-400/30",
  simulated_gps: "bg-slate-500/15 text-slate-300 border-slate-400/30",
  simulated_fallback: "bg-amber-500/12 text-amber-200 border-amber-500/30",
  DETERMINISTIC_FALLBACK: "bg-white/[0.05] text-slate-300 border-white/15",
  LLM_GEMINI: "bg-sky-500/15 text-sky-300 border-sky-400/40",
  open_meteo_live: "bg-emerald-500/12 text-emerald-300 border-emerald-500/35",
  LIVE_API: "bg-emerald-500/12 text-emerald-300 border-emerald-500/35",
  FAILED: "bg-red-500/12 text-red-400 border-red-500/35",
  REJECTED: "bg-red-500/12 text-red-400 border-red-500/35",
  CANCELLED: "bg-red-500/12 text-red-400 border-red-500/35",
  STANDBY: "bg-white/[0.04] text-slate-400 border-white/10",
};

export const StatusBadge: React.FC<{ value: string; className?: string }> = ({ value, className = "" }) => {
  const tone = TONE_MAP[value] || "bg-white/[0.05] text-slate-300 border-white/15";
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-md text-[10px] font-mono font-medium uppercase tracking-wider border whitespace-nowrap ${tone} ${className}`}
    >
      {value.replace(/_/g, " ")}
    </span>
  );
};
