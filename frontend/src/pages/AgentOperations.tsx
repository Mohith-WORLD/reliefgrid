import React, { useState } from "react";
import { motion } from "motion/react";
import {
  ArrowRight,
  Bot,
  ChevronDown,
  ChevronUp,
  Cpu,
  GitBranch,
  MessageSquare,
  Play,
} from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import type { AgentExecution, AgentMessage, AgentsStatusResponse } from "../types";

interface AgentOperationsProps {
  agentsStatus: AgentsStatusResponse | null;
  executions: AgentExecution[];
  messages: AgentMessage[];
  onRunSwarm: (workflowType: string) => void;
  busyAction: string | null;
}

const AGENT_LABELS: Record<string, string> = {
  disaster_intelligence: "DISASTER INTEL",
  demand_assessment: "DEMAND ASSESS",
  supply_chain: "SUPPLY CHAIN",
  fleet_intelligence: "FLEET INTEL",
  route_optimisation: "ROUTE OPT",
  emergency_orchestrator: "ORCHESTRATOR",
  human_commander: "COMMANDER",
};

const TOPOLOGY_ORDER = [
  "emergency_orchestrator",
  "disaster_intelligence",
  "demand_assessment",
  "supply_chain",
  "fleet_intelligence",
  "route_optimisation",
];

export const AgentOperations: React.FC<AgentOperationsProps> = ({
  agentsStatus,
  executions,
  messages,
  onRunSwarm,
  busyAction,
}) => {
  const [expandedExecId, setExpandedExecId] = useState<number | null>(null);
  const agents = agentsStatus?.agents || [];
  const agentByName = Object.fromEntries(agents.map((a) => [a.agent_name, a]));
  const latestWorkflowType = executions[0]?.workflow_type || "INITIAL_RESPONSE";

  return (
    <div className="space-y-4">
      {/* Header & Manual Swarm Controls */}
      <div className="cmd-surface rounded-lg p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-bold text-white flex items-center gap-2">
            <GitBranch className="w-4 h-4 text-sky-400" strokeWidth={1.75} />
            LangGraph Multi-Agent Swarm Architecture (6 Specialised Agents)
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Live node executions, Gemini reasoning outputs, and structured inter-agent state messages persisted in SQLite.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <motion.button
            whileTap={{ scale: 0.98 }}
            onClick={() => onRunSwarm("INITIAL_RESPONSE")}
            disabled={busyAction !== null}
            className="px-3 py-1.5 rounded-md bg-sky-500 hover:bg-sky-400 disabled:opacity-50 text-slate-950 text-xs font-bold flex items-center gap-1.5 transition-colors"
          >
            <Play className="w-3.5 h-3.5" /> Run Response Graph
          </motion.button>
          <motion.button
            whileTap={{ scale: 0.98 }}
            onClick={() => onRunSwarm("DYNAMIC_REPLANNING")}
            disabled={busyAction !== null}
            className="px-3 py-1.5 rounded-md bg-amber-500/20 hover:bg-amber-500/35 border border-amber-500/40 disabled:opacity-50 text-amber-200 text-xs font-semibold flex items-center gap-1.5 transition-colors"
          >
            <Cpu className="w-3.5 h-3.5" /> Run Replanning Graph
          </motion.button>
        </div>
      </div>

      {/* Live Visual Swarm Topology Pipeline */}
      <div className="cmd-surface rounded-lg p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <span className="text-[11px] font-mono uppercase tracking-wider text-slate-400">
            Active LangGraph Execution Path ({latestWorkflowType})
          </span>
          <span className="text-[10px] font-mono text-slate-400">
            Conditional Routing: INITIAL_RESPONSE vs DYNAMIC_REPLANNING
          </span>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-2.5">
          {TOPOLOGY_ORDER.map((name, idx) => {
            const card = agentByName[name];
            const skippedInReplan =
              latestWorkflowType === "DYNAMIC_REPLANNING" && name === "demand_assessment";
            return (
              <div
                key={name}
                className={`cmd-inset rounded-md p-2.5 border transition-colors ${
                  skippedInReplan
                    ? "opacity-45 border-white/[0.04]"
                    : card?.status === "SUCCESS"
                    ? "border-sky-500/35"
                    : "border-white/[0.08]"
                }`}
              >
                <div className="flex items-center justify-between text-[10px] font-mono text-slate-500">
                  <span>NODE 0{idx + 1}</span>
                  <span className="tabular-nums">{card?.duration_ms ?? 0}ms</span>
                </div>
                <div className="text-xs font-bold text-white mt-1 truncate">
                  {AGENT_LABELS[name] || name}
                </div>
                <div className="mt-2 flex items-center justify-between gap-1">
                  <StatusBadge value={card?.execution_mode || "STANDBY"} />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* 6 Specialised Agent Detail Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
        {agents.map((ag) => (
          <div
            key={ag.agent_name}
            className="cmd-surface rounded-lg p-4 flex flex-col justify-between space-y-3"
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <div className="w-8 h-8 rounded-md bg-sky-500/12 border border-sky-400/30 flex items-center justify-center text-sky-400 shrink-0">
                    <Bot className="w-4 h-4" strokeWidth={1.75} />
                  </div>
                  <div>
                    <h3 className="text-xs font-bold text-white">{ag.display_name}</h3>
                    <span className="text-[10px] font-mono tabular-nums text-slate-400">
                      Runs: {ag.total_runs} | {ag.duration_ms}ms
                    </span>
                  </div>
                </div>
                <div className="flex flex-col items-end gap-1">
                  <StatusBadge value={ag.status} />
                  <StatusBadge value={ag.execution_mode} />
                </div>
              </div>

              <p className="text-[11px] text-slate-400 mt-2.5 leading-relaxed">{ag.responsibility}</p>

              <div className="mt-3 cmd-inset rounded-md p-2.5 text-[11px]">
                <div className="text-[10px] font-mono uppercase tracking-wider text-slate-500">
                  Current / Last Task
                </div>
                <div className="text-sky-300 font-medium mt-0.5">{ag.current_task}</div>
                <div className="text-[10px] font-mono uppercase tracking-wider text-slate-500 mt-2">
                  Latest Reasoning Output
                </div>
                <div className="text-slate-200 mt-0.5 leading-relaxed">{ag.latest_output}</div>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-1 pt-2 border-t border-white/[0.08] text-[10px] font-mono text-slate-400">
              <span className="truncate max-w-[70%]">Tools: {ag.tools.join(", ")}</span>
              <span className="tabular-nums">
                {ag.last_execution_time
                  ? new Date(ag.last_execution_time).toLocaleTimeString()
                  : "Standby"}
              </span>
            </div>
          </div>
        ))}
      </div>

      {/* Structured Message Bus & Execution Audit Feed */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="cmd-surface rounded-lg p-4">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-3 flex items-center gap-2">
            <MessageSquare className="w-4 h-4 text-sky-400" strokeWidth={1.75} /> Inter-Agent Structured Message Bus
          </h3>
          {messages.length === 0 ? (
            <div className="text-xs text-slate-500 py-10 text-center border border-dashed border-white/10 rounded-md">
              No inter-agent messages recorded yet. Start a flood simulation to observe swarm coordination.
            </div>
          ) : (
            <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
              {messages.map((msg) => (
                <div
                  key={msg.id}
                  className="cmd-inset rounded-md p-2.5 text-xs space-y-1"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 font-mono text-[11px]">
                      <span className="text-sky-300 font-bold">
                        [{AGENT_LABELS[msg.sender_agent] || msg.sender_agent}]
                      </span>
                      <ArrowRight className="w-3 h-3 text-slate-500" />
                      <span className="text-emerald-300 font-semibold">
                        {AGENT_LABELS[msg.recipient_agent] || msg.recipient_agent}
                      </span>
                    </div>
                    <span className="text-[10px] font-mono tabular-nums text-slate-500">
                      {msg.run_id} | {new Date(msg.created_at).toLocaleTimeString()}
                    </span>
                  </div>
                  <p className="text-slate-200 leading-relaxed">{msg.summary}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="cmd-surface rounded-lg p-4">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-3">
            Agent Execution Audit Log (Inspectable Payloads)
          </h3>
          {executions.length === 0 ? (
            <div className="text-xs text-slate-500 py-10 text-center border border-dashed border-white/10 rounded-md">
              No agent executions recorded yet.
            </div>
          ) : (
            <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
              {executions.map((ex) => {
                const isExpanded = expandedExecId === ex.id;
                return (
                  <div
                    key={ex.id}
                    className="cmd-inset rounded-md p-2.5 text-xs space-y-1.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <span className="font-mono font-bold text-amber-300">
                          [{AGENT_LABELS[ex.agent_name] || ex.agent_name}]
                        </span>
                        <StatusBadge value={ex.status} />
                        <StatusBadge value={ex.execution_mode} />
                      </div>
                      <span className="font-mono text-[10px] tabular-nums text-slate-400">
                        {ex.workflow_type} | {ex.duration_ms}ms
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-400">{ex.current_task}</div>
                    <p className="text-slate-200 leading-relaxed">{ex.output_summary}</p>
                    {ex.structured_output_json && (
                      <div>
                        <button
                          onClick={() => setExpandedExecId(isExpanded ? null : ex.id)}
                          aria-expanded={isExpanded}
                          className="text-[10px] font-mono text-sky-400 hover:text-sky-300 flex items-center gap-1"
                        >
                          {isExpanded ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
                          {isExpanded ? "Hide Structured Output" : "Inspect Structured Output"}
                        </button>
                        {isExpanded && (
                          <pre className="mt-1.5 p-2 rounded bg-black/50 border border-white/10 text-[10px] font-mono text-slate-300 overflow-x-auto">
                            {JSON.stringify(ex.structured_output_json, null, 2)}
                          </pre>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
