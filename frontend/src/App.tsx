import React, { Suspense, lazy, useCallback, useEffect, useState } from "react";
import { AnimatePresence, MotionConfig, motion } from "motion/react";
import { api, createWebSocketConnection } from "./api/client";
import { Layout, type ScreenId } from "./components/Layout";
import type {
  AffectedZone,
  AgentExecution,
  AgentMessage,
  AgentsStatusResponse,
  DashboardStats,
  Delivery,
  EmergencyRequest,
  Incident,
  InventoryItem,
  OperationalEvent,
  RoadDisruption,
  RoadSegment,
  SeverityLevel,
  Supplier,
  SupplyCategory,
  Vehicle,
  Warehouse,
} from "./types";

const CommandCentre = lazy(() =>
  import("./pages/CommandCentre").then((m) => ({ default: m.CommandCentre }))
);
const LiveMap = lazy(() =>
  import("./pages/LiveMap").then((m) => ({ default: m.LiveMap }))
);
const AgentOperations = lazy(() =>
  import("./pages/AgentOperations").then((m) => ({ default: m.AgentOperations }))
);
const SupplyChain = lazy(() =>
  import("./pages/SupplyChain").then((m) => ({ default: m.SupplyChain }))
);
const FleetOperations = lazy(() =>
  import("./pages/FleetOperations").then((m) => ({ default: m.FleetOperations }))
);
const EmergencyRequests = lazy(() =>
  import("./pages/EmergencyRequests").then((m) => ({ default: m.EmergencyRequests }))
);

const ScreenSkeleton: React.FC = () => (
  <div className="space-y-4 animate-pulse" aria-label="Loading operational panel">
    <div className="h-12 rounded-lg bg-white/[0.04] border border-white/[0.06]" />
    <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-8 gap-3">
      {Array.from({ length: 8 }).map((_, idx) => (
        <div key={idx} className="h-24 rounded-lg bg-white/[0.04] border border-white/[0.06]" />
      ))}
    </div>
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
      <div className="h-56 rounded-lg bg-white/[0.04] border border-white/[0.06]" />
      <div className="h-56 rounded-lg bg-white/[0.04] border border-white/[0.06] lg:col-span-2" />
    </div>
  </div>
);

interface VehiclePositionDelta {
  tick: number;
  vehicles: {
    vehicle_id: number;
    delivery_id: number;
    lat: number;
    lng: number;
    progress_pct: number;
    eta_minutes: number;
  }[];
}

export function App() {
  const [activeScreen, setActiveScreen] = useState<ScreenId>("command");
  const [wsConnected, setWsConnected] = useState(false);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [banner, setBanner] = useState<{
    text: string;
    tone: "info" | "warning" | "error" | "success";
  } | null>(null);

  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [zones, setZones] = useState<AffectedZone[]>([]);
  const [requests, setRequests] = useState<EmergencyRequest[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [inventory, setInventory] = useState<InventoryItem[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [deliveries, setDeliveries] = useState<Delivery[]>([]);
  const [disruptions, setDisruptions] = useState<RoadDisruption[]>([]);
  const [roadSegments, setRoadSegments] = useState<RoadSegment[]>([]);
  const [agentsStatus, setAgentsStatus] = useState<AgentsStatusResponse | null>(null);
  const [executions, setExecutions] = useState<AgentExecution[]>([]);
  const [messages, setMessages] = useState<AgentMessage[]>([]);
  const [events, setEvents] = useState<OperationalEvent[]>([]);

  const refreshAll = useCallback(async () => {
    try {
      const [
        st,
        inc,
        zn,
        req,
        sup,
        wh,
        inv,
        veh,
        del,
        dis,
        segs,
        agSt,
        agEx,
        agMsg,
        evs,
      ] = await Promise.all([
        api.getStats(),
        api.getIncidents(),
        api.getAffectedZones(),
        api.getRequests(),
        api.getSuppliers(),
        api.getWarehouses(),
        api.getInventory(),
        api.getVehicles(),
        api.getDeliveries(),
        api.getDisruptions(),
        api.getRoadSegments(),
        api.getAgentsStatus(),
        api.getAgentExecutions(),
        api.getAgentMessages(),
        api.getEvents(),
      ]);
      setStats(st);
      setIncidents(inc);
      setZones(zn);
      setRequests(req);
      setSuppliers(sup);
      setWarehouses(wh);
      setInventory(inv);
      setVehicles(veh);
      setDeliveries(del);
      setDisruptions(dis);
      setRoadSegments(segs);
      setAgentsStatus(agSt);
      setExecutions(agEx);
      setMessages(agMsg);
      setEvents(evs);
    } catch (err) {
      setBanner({
        text: `Backend sync error: ${err instanceof Error ? err.message : String(err)}`,
        tone: "error",
      });
    }
  }, []);

  const refreshInventorySlice = useCallback(async () => {
    try {
      const [st, wh, inv] = await Promise.all([
        api.getStats(),
        api.getWarehouses(),
        api.getInventory(),
      ]);
      setStats(st);
      setWarehouses(wh);
      setInventory(inv);
    } catch {
      // ignore transient delta error
    }
  }, []);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    const cleanup = createWebSocketConnection((event, data) => {
      if (event === "ws_connected") {
        setWsConnected(true);
        return;
      }
      if (event === "ws_disconnected") {
        setWsConnected(false);
        return;
      }
      if (event === "vehicle_positions" && data && typeof data === "object") {
        const delta = data as VehiclePositionDelta;
        const byVehicle = new Map(delta.vehicles.map((v) => [v.vehicle_id, v]));
        const byDelivery = new Map(delta.vehicles.map((v) => [v.delivery_id, v]));
        setVehicles((prev) =>
          prev.map((v) => {
            const u = byVehicle.get(v.id);
            return u
              ? {
                  ...v,
                  current_lat: u.lat,
                  current_lng: u.lng,
                  eta_minutes: u.eta_minutes,
                  status: "EN_ROUTE",
                }
              : v;
          })
        );
        setDeliveries((prev) =>
          prev.map((d) => {
            const u = byDelivery.get(d.id);
            return u
              ? { ...d, progress_pct: u.progress_pct, eta_minutes: u.eta_minutes }
              : d;
          })
        );
        setStats((prev) => (prev ? { ...prev, simulation_tick: delta.tick } : prev));
        return;
      }
      if (event === "simulation_control" && data && typeof data === "object") {
        const ctrl = data as {
          simulation_running: boolean;
          simulation_paused: boolean;
          simulation_tick: number;
        };
        setStats((prev) => (prev ? { ...prev, ...ctrl } : prev));
        return;
      }
      if (event === "inventory_updated") {
        refreshInventorySlice();
        return;
      }
      refreshAll();
    });
    return cleanup;
  }, [refreshAll, refreshInventorySlice]);

  // Serverless polling fallback when WebSocket is unavailable (e.g. Vercel deployment)
  useEffect(() => {
    if (wsConnected || !stats?.simulation_running || stats?.simulation_paused) {
      return;
    }
    const timer = window.setInterval(async () => {
      try {
        await api.stepSimulation();
        await refreshAll();
      } catch {
        // ignore transient serverless poll errors
      }
    }, 3000);
    return () => window.clearInterval(timer);
  }, [wsConnected, stats?.simulation_running, stats?.simulation_paused, refreshAll]);

  const runAction = async (
    actionName: string,
    fn: () => Promise<void>,
    successMsg?: string,
    tone: "info" | "warning" | "success" = "success"
  ) => {
    setBusyAction(actionName);
    try {
      await fn();
      await refreshAll();
      if (successMsg) {
        setBanner({ text: successMsg, tone });
      }
    } catch (err) {
      setBanner({
        text: err instanceof Error ? err.message : String(err),
        tone: "error",
      });
    } finally {
      setBusyAction(null);
    }
  };

  return (
    <MotionConfig reducedMotion="user">
      <Layout
        activeScreen={activeScreen}
        onSelectScreen={setActiveScreen}
        stats={stats}
        wsConnected={wsConnected}
        busyAction={busyAction}
        bannerMessage={banner}
        onStartSim={() =>
          runAction(
            "start",
            async () => {
              await api.startSimulation(false);
            },
            "Hyderabad flood emergency simulation started. All 6 LangGraph agents executed; review and approve staged relief orders.",
            "info"
          )
        }
        onPauseSim={() =>
          runAction(
            "pause",
            async () => {
              await api.pauseSimulation();
            },
            "Simulation paused.",
            "info"
          )
        }
        onResumeSim={() =>
          runAction(
            "resume",
            async () => {
              await api.resumeSimulation();
            },
            "Simulation resumed.",
            "success"
          )
        }
        onStepSim={() =>
          runAction("step", async () => {
            await api.stepSimulation();
          })
        }
        onSimulateDisruption={() =>
          runAction(
            "disruption",
            async () => {
              await api.simulateDisruption();
            },
            "Road disruption injected. Dynamic replanning workflow completed across impacted routes.",
            "warning"
          )
        }
        onResetSim={() =>
          runAction(
            "reset",
            async () => {
              await api.resetSimulation();
            },
            "Operational database reset to clean Hyderabad baseline.",
            "info"
          )
        }
        onApproveAll={() =>
          runAction(
            "approve_all",
            async () => {
              await api.approveAllDeliveries();
            },
            "All pending relief orders approved and dispatched. Simulated GPS tracking active.",
            "success"
          )
        }
      >
        <Suspense fallback={<ScreenSkeleton />}>
          <AnimatePresence mode="wait">
            <motion.div
              key={activeScreen}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.18, ease: "easeOut" }}
            >
              {activeScreen === "command" && (
                <CommandCentre
                  stats={stats}
                  incidents={incidents}
                  deliveries={deliveries}
                  inventory={inventory}
                  disruptions={disruptions}
                  events={events}
                  onApproveDelivery={(id, decision) =>
                    runAction(
                      "approve",
                      async () => {
                        await api.approveDelivery(id, decision);
                      },
                      `Delivery order ${decision === "APPROVE" ? "approved & dispatched" : "rejected"}.`,
                      decision === "APPROVE" ? "success" : "warning"
                    )
                  }
                  onNavigateMap={() => setActiveScreen("map")}
                  onNavigateAgents={() => setActiveScreen("agents")}
                />
              )}

              {activeScreen === "map" && (
                <LiveMap
                  zones={zones}
                  requests={requests}
                  warehouses={warehouses}
                  suppliers={suppliers}
                  vehicles={vehicles}
                  deliveries={deliveries}
                  disruptions={disruptions}
                  roadSegments={roadSegments}
                  onTriggerDisruptionOnSegment={(segId) =>
                    runAction(
                      "disruption",
                      async () => {
                        await api.simulateDisruption(segId);
                      },
                      `Road segment ${segId} disrupted. Dynamic replanning executed.`,
                      "warning"
                    )
                  }
                />
              )}

              {activeScreen === "agents" && (
                <AgentOperations
                  agentsStatus={agentsStatus}
                  executions={executions}
                  messages={messages}
                  busyAction={busyAction}
                  onRunSwarm={(wf) =>
                    runAction(
                      "swarm",
                      async () => {
                        await api.runAgentWorkflow(wf);
                      },
                      `Executed ${wf} across 6-agent LangGraph swarm.`,
                      "success"
                    )
                  }
                />
              )}

              {activeScreen === "supply" && (
                <SupplyChain
                  suppliers={suppliers}
                  warehouses={warehouses}
                  inventory={inventory}
                  onAdjustInventory={(id, delta) =>
                    runAction(
                      "inventory",
                      async () => {
                        await api.adjustInventory(id, delta);
                      },
                      "Warehouse inventory updated.",
                      "success"
                    )
                  }
                  onSetInventoryTotal={(id, totalQty) =>
                    runAction(
                      "inventory",
                      async () => {
                        await api.setInventoryTotal(id, totalQty);
                      },
                      `Warehouse stock set to ${totalQty} units.`,
                      "success"
                    )
                  }
                />
              )}

              {activeScreen === "fleet" && (
                <FleetOperations
                  vehicles={vehicles}
                  deliveries={deliveries}
                  stats={stats}
                  onPauseSim={() =>
                    runAction("pause", async () => {
                      await api.pauseSimulation();
                    })
                  }
                  onResumeSim={() =>
                    runAction("resume", async () => {
                      await api.resumeSimulation();
                    })
                  }
                  onStepSim={() =>
                    runAction("step", async () => {
                      await api.stepSimulation();
                    })
                  }
                  onOpenMap={() => setActiveScreen("map")}
                />
              )}

              {activeScreen === "requests" && (
                <EmergencyRequests
                  requests={requests}
                  busyAction={busyAction}
                  onCreateRequest={async (payload: {
                    location_name: string;
                    latitude: number;
                    longitude: number;
                    supply_category: SupplyCategory;
                    quantity_requested: number;
                    population_affected: number;
                    urgency: SeverityLevel;
                    auto_coordinate: boolean;
                  }) => {
                    await runAction(
                      "create_req",
                      async () => {
                        await api.createRequest(payload);
                      },
                      `Emergency request created for ${payload.location_name}.`,
                      "success"
                    );
                  }}
                  onUpdateRequest={async (id, payload) => {
                    await runAction(
                      "update_req",
                      async () => {
                        await api.updateRequest(id, payload);
                      },
                      "Emergency request updated.",
                      "success"
                    );
                  }}
                  onReprioritise={() =>
                    runAction(
                      "reprioritise",
                      async () => {
                        await api.reprioritiseRequests();
                      },
                      "Demand priorities recalculated.",
                      "info"
                    )
                  }
                />
              )}
            </motion.div>
          </AnimatePresence>
        </Suspense>
      </Layout>
    </MotionConfig>
  );
}

export default App;
