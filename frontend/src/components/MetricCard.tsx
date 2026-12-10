import React from "react";
import { motion } from "motion/react";

interface MetricCardProps {
  label: string;
  value: string | number;
  sublabel?: string;
  accent?: "default" | "red" | "amber" | "green" | "sky";
  icon?: React.ReactNode;
}

const ACCENT_STYLES: Record<string, { border: string; value: string; bar: string }> = {
  default: {
    border: "border-white/[0.08] hover:border-white/[0.16]",
    value: "text-white",
    bar: "bg-slate-600/40",
  },
  red: {
    border: "border-red-500/30 hover:border-red-400/50",
    value: "text-red-300",
    bar: "bg-red-500",
  },
  amber: {
    border: "border-amber-500/30 hover:border-amber-400/50",
    value: "text-amber-300",
    bar: "bg-amber-400",
  },
  green: {
    border: "border-emerald-500/30 hover:border-emerald-400/50",
    value: "text-emerald-300",
    bar: "bg-emerald-400",
  },
  sky: {
    border: "border-sky-500/30 hover:border-sky-400/50",
    value: "text-sky-300",
    bar: "bg-sky-400",
  },
};

export const MetricCard: React.FC<MetricCardProps> = ({
  label,
  value,
  sublabel,
  accent = "default",
  icon,
}) => {
  const style = ACCENT_STYLES[accent];
  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: "easeOut" }}
      className={`cmd-surface rounded-lg p-3.5 relative overflow-hidden transition-colors ${style.border}`}
    >
      <div className={`absolute top-0 left-0 right-0 h-[2px] ${style.bar} opacity-75`} />
      <div className="flex items-center justify-between text-[11px] uppercase tracking-wider text-slate-400 font-medium">
        <span className="truncate">{label}</span>
        {icon && <span className="text-slate-400 shrink-0">{icon}</span>}
      </div>
      <div className={`mt-2 text-2xl font-bold font-mono tracking-tight tabular-nums ${style.value}`}>
        {value}
      </div>
      {sublabel && <div className="mt-1 text-[11px] text-slate-400 truncate">{sublabel}</div>}
    </motion.div>
  );
};
