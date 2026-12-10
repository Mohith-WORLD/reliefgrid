import React, { useEffect, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import {
  Activity,
  AlertTriangle,
  Bot,
  Box,
  Cpu,
  Flame,
  MapPin,
  Pause,
  Play,
  Radio,
  RotateCcw,
  ShieldAlert,
  StepForward,
  Truck,
  Wifi,
  WifiOff,
} from "lucide-react";
import type { DashboardStats } from "../types";

export type ScreenId =
  | "command"
  | "map"
  | "agents"
  | "supply"
  | "fleet"
  | "requests";

interface LayoutProps {
  activeScreen: ScreenId;
  onSelectScreen: (id: ScreenId) => void;
  stats: DashboardStats | null;
  wsConnected: boolean;
  busyAction: string | null;
  bannerMessage: { text: string; tone: "info" | "warning" | "error" | "success" } | null;
  onStartSim: () => void;
  onPauseSim: () => void;
  onResumeSim: () => void;
  onStepSim: () => void;
  onSimulateDisruption: () => void;
  onResetSim: () => void;
  onApproveAll: () => void;
  children: React.ReactNode;
}

const NAV_ITEMS: { id: ScreenId; label: string; icon: React.ReactNode }[] = [
  { id: "command", label: "Command Centre", icon: <Activity className="w-4 h-4" strokeWidth={1.75} /> },
  { id: "map", label: "Live Emergency Map", icon: <MapPin className="w-4 h-4" strokeWidth={1.75} /> },
  { id: "agents", label: "AI Agent Operations", icon: <Bot className="w-4 h-4" strokeWidth={1.75} /> },
  { id: "supply", label: "Supply Chain", icon: <Box className="w-4 h-4" strokeWidth={1.75} /> },
  { id: "fleet", label: "Fleet Operations", icon: <Truck className="w-4 h-4" strokeWidth={1.75} /> },
  { id: "requests", label: "Emergency Requests", icon: <AlertTriangle className="w-4 h-4" strokeWidth={1.75} /> },
];

export const Layout: React.FC<LayoutProps> = ({
  activeScreen,
  onSelectScreen,
  stats,
  wsConnected,
  busyAction,
  bannerMessage,
  onStartSim,
  onPauseSim,
  onResumeSim,
  onStepSim,
  onSimulateDisruption,
  onResetSim,
  onApproveAll,
  children,
}) => {
  const [istClock, setIstClock] = useState<string>(() =>
    new Date().toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour12: false })
  );

  useEffect(() => {
    const timer = window.setInterval(() => {
      setIstClock(new Date().toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour12: false }));
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <div className="min-h-[100dvh] bg-[#06070a] text-slate-100 flex flex-col">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:px-3 focus:py-2 focus:rounded-md focus:bg-sky-500 focus:text-slate-950 focus:font-bold focus:text-xs"
      >
        Skip to main content
      </a>
      {/* Single-Line Tactical Command Header */}
      <header className="border-b border-white/[0.08] bg-[#090c12]/95 backdrop-blur-md px-4 py-2.5 flex items-center justify-between gap-3 sticky top-0 z-30">
        <div className="flex items-center gap-3 shrink-0">
          <div className="w-9 h-9 rounded-lg bg-sky-500/12 border border-sky-400/35 flex items-center justify-center text-sky-400 shadow-inner">
            <ShieldAlert className="w-5 h-5" strokeWidth={1.75} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-bold tracking-wider text-sm text-white">RELIEFGRID</span>
              <span className="text-[10px] font-mono px-1.5 py-0.5 rounded-md bg-white/[0.05] text-slate-300 border border-white/10 whitespace-nowrap">
                HYD SECTOR OPS
              </span>
            </div>
            <p className="text-[11px] text-slate-400 hidden sm:block">
              Autonomous Emergency Logistics Swarm
            </p>
          </div>
        </div>

        {/* Simulation & Flagship Replanning Controls */}
        <div className="flex items-center gap-1.5 overflow-x-auto">
          <motion.button
            whileTap={{ scale: 0.98 }}
            onClick={onStartSim}
            disabled={busyAction !== null}
            className="px-3 py-1.5 rounded-md bg-sky-500 hover:bg-sky-400 disabled:opacity-50 text-slate-950 text-xs font-bold tracking-wide flex items-center gap-1.5 whitespace-nowrap transition-colors"
          >
            <Flame className="w-3.5 h-3.5" strokeWidth={2} />
            {busyAction === "start" ? "INITIALISING..." : "START FLOOD EMERGENCY SIMULATION"}
          </motion.button>

          <motion.button
            whileTap={{ scale: 0.98 }}
            onClick={onSimulateDisruption}
            disabled={busyAction !== null}
            className="px-3 py-1.5 rounded-md bg-red-500/90 hover:bg-red-500 disabled:opacity-50 text-white text-xs font-semibold tracking-wide flex items-center gap-1.5 border border-red-400/40 whitespace-nowrap transition-colors"
          >
            <AlertTriangle className="w-3.5 h-3.5" strokeWidth={1.75} />
            {busyAction === "disruption" ? "REPLANNING..." : "SIMULATE ROAD DISRUPTION"}
          </motion.button>

          <div className="h-5 w-[1px] bg-white/10 mx-1 hidden md:block" />

          {stats?.simulation_running && !stats.simulation_paused ? (
            <motion.button
              whileTap={{ scale: 0.98 }}
              onClick={onPauseSim}
              disabled={busyAction !== null}
              className="px-2.5 py-1.5 rounded-md bg-[#101520] hover:bg-[#171f30] border border-white/10 text-slate-200 text-xs flex items-center gap-1 whitespace-nowrap"
              title="Pause GPS Simulation"
            >
              <Pause className="w-3.5 h-3.5" strokeWidth={1.75} /> Pause
            </motion.button>
          ) : (
            <motion.button
              whileTap={{ scale: 0.98 }}
              onClick={onResumeSim}
              disabled={busyAction !== null || !stats?.simulation_running}
              className="px-2.5 py-1.5 rounded-md bg-[#101520] hover:bg-[#171f30] disabled:opacity-40 border border-white/10 text-slate-200 text-xs flex items-center gap-1 whitespace-nowrap"
              title="Resume GPS Simulation"
            >
              <Play className="w-3.5 h-3.5" strokeWidth={1.75} /> Resume
            </motion.button>
          )}

          <motion.button
            whileTap={{ scale: 0.98 }}
            onClick={onStepSim}
            disabled={busyAction !== null}
            className="px-2.5 py-1.5 rounded-md bg-[#101520] hover:bg-[#171f30] border border-white/10 text-slate-200 text-xs flex items-center gap-1 whitespace-nowrap"
            title="Advance single GPS tick"
          >
            <StepForward className="w-3.5 h-3.5" strokeWidth={1.75} /> Step
          </motion.button>

          <motion.button
            whileTap={{ scale: 0.98 }}
            onClick={onResetSim}
            disabled={busyAction !== null}
            className="px-2.5 py-1.5 rounded-md bg-[#101520] hover:bg-[#171f30] border border-white/10 text-slate-300 text-xs flex items-center gap-1 whitespace-nowrap"
            title="Reset Simulation"
          >
            <RotateCcw className="w-3.5 h-3.5" strokeWidth={1.75} /> Reset
          </motion.button>
        </div>

        {/* Telemetry Status */}
        <div className="hidden xl:flex items-center gap-2 text-[11px] font-mono tabular-nums shrink-0">
          <span className="px-2 py-1 rounded-md bg-[#101520] border border-white/10 text-slate-300">
            HYD {istClock} IST
          </span>
          <span
            className={`px-2 py-1 rounded-md border flex items-center gap-1.5 ${
              wsConnected
                ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                : "bg-amber-500/10 border-amber-500/30 text-amber-300"
            }`}
          >
            {wsConnected ? <Wifi className="w-3 h-3" /> : <WifiOff className="w-3 h-3" />}
            {wsConnected ? "LIVE" : "SYNC"}
          </span>
          <span className="px-2 py-1 rounded-md bg-[#101520] border border-white/10 text-slate-300 flex items-center gap-1">
            <Cpu className="w-3 h-3 text-sky-400" />
            T-{stats?.simulation_tick ?? 0}
          </span>
        </div>
      </header>

      {/* Human-in-the-loop Dispatch Approval Gate Banner */}
      <AnimatePresence>
        {stats && stats.pending_approval_deliveries > 0 && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            className="bg-amber-500/10 border-b border-amber-500/30 px-4 py-2 flex flex-wrap items-center justify-between gap-2 text-xs overflow-hidden"
          >
            <div className="flex items-center gap-2 text-amber-200">
              <Radio className="w-4 h-4 text-amber-400 shrink-0" />
              <span>
                <strong>HUMAN DISPATCH GATE:</strong> {stats.pending_approval_deliveries} relief order(s)
                staged with reserved inventory and assigned vehicles awaiting commander authorisation.
              </span>
            </div>
            <div className="flex items-center gap-2">
              <motion.button
                whileTap={{ scale: 0.98 }}
                onClick={onApproveAll}
                disabled={busyAction !== null}
                className="px-3 py-1 rounded-md bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-xs transition-colors"
              >
                Approve &amp; Dispatch All ({stats.pending_approval_deliveries})
              </motion.button>
              <button
                onClick={() => onSelectScreen("command")}
                className="px-2.5 py-1 rounded-md bg-[#101520] border border-white/10 text-slate-200 hover:bg-[#171f30]"
              >
                Inspect Queue
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Transient Feedback Strip */}
      <div aria-live="polite" aria-atomic="true">
        <AnimatePresence>
          {bannerMessage && (
            <motion.div
              role={bannerMessage.tone === "error" ? "alert" : "status"}
              initial={{ opacity: 0, y: -6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              className={`px-4 py-1.5 text-xs border-b flex items-center justify-between ${
                bannerMessage.tone === "error"
                  ? "bg-red-500/12 border-red-500/30 text-red-200"
                  : bannerMessage.tone === "warning"
                  ? "bg-amber-500/12 border-amber-500/30 text-amber-200"
                  : bannerMessage.tone === "success"
                  ? "bg-emerald-500/12 border-emerald-500/30 text-emerald-200"
                  : "bg-sky-500/12 border-sky-500/30 text-sky-200"
              }`}
            >
              <span>{bannerMessage.text}</span>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Operational Workspace */}
      <div className="flex flex-1 min-h-0">
        {/* Sidebar Rail */}
        <aside className="w-56 shrink-0 border-r border-white/[0.08] bg-[#080a0f] p-3 flex flex-col justify-between">
          <nav className="space-y-1">
            {NAV_ITEMS.map((item) => {
              const active = activeScreen === item.id;
              let badge: number | null = null;
              if (item.id === "requests" && stats) badge = stats.pending_requests;
              if (item.id === "map" && stats && stats.active_disruptions > 0) badge = stats.active_disruptions;
              if (item.id === "fleet" && stats) badge = stats.active_vehicles;

              return (
                <button
                  key={item.id}
                  onClick={() => onSelectScreen(item.id)}
                  aria-current={active ? "page" : undefined}
                  className={`relative w-full flex items-center justify-between px-3 py-2 rounded-md text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 ${
                    active ? "text-sky-300" : "text-slate-400 hover:text-slate-200 hover:bg-white/[0.03]"
                  }`}
                >
                  {active && (
                    <motion.span
                      layoutId="activeNavPill"
                      transition={{ type: "spring", stiffness: 380, damping: 32 }}
                      className="absolute inset-0 rounded-md bg-sky-500/12 border border-sky-400/30 -z-0"
                    />
                  )}
                  <span className="relative z-10 flex items-center gap-2.5">
                    {item.icon}
                    {item.label}
                  </span>
                  {badge !== null && badge > 0 && (
                    <span className="relative z-10 px-1.5 py-0.5 text-[10px] font-mono tabular-nums rounded bg-[#101520] text-slate-200 border border-white/10">
                      {badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>

          <div className="mt-6 pt-3 border-t border-white/[0.08] space-y-2.5 text-[11px] text-slate-400">
            <div className="cmd-inset rounded-md p-2.5">
              <div className="uppercase tracking-wider text-[10px] text-slate-500">Swarm Engine</div>
              <div className="font-mono text-[10px] text-sky-300 mt-1 break-words leading-relaxed">
                {stats?.llm_mode || "Loading..."}
              </div>
            </div>
            <div className="px-1">
              <div className="uppercase tracking-wider text-[10px] text-slate-500">Operational Notice</div>
              <p className="text-[10px] text-slate-400 leading-relaxed mt-0.5">
                Decision-support prototype. Simulated GPS &amp; inventory require commander dispatch approval.
              </p>
            </div>
          </div>
        </aside>

        {/* Main View */}
        <main id="main-content" tabIndex={-1} className="flex-1 min-w-0 p-4 overflow-y-auto focus:outline-none">
          {children}
        </main>
      </div>
    </div>
  );
};
