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
  Supplier,
  SupplyCategory,
  SeverityLevel,
  Vehicle,
  Warehouse,
} from "../types";

const API_BASE = "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const sessionToken =
    typeof window !== "undefined" ? window.sessionStorage.getItem("reliefgrid_commander_token") : null;
  const token = sessionToken || (import.meta.env.VITE_COMMANDER_TOKEN as string | undefined);
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(token ? { "X-Commander-Token": token } : {}),
      ...(init?.headers || {}),
    },
    ...init,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      detail = body.detail || JSON.stringify(body);
    } catch {
      // ignore parse failure
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getStats: () => request<DashboardStats>("/api/dashboard/stats"),
  getEvents: (limit = 40) => request<OperationalEvent[]>(`/api/dashboard/events?limit=${limit}`),
  getWeather: () => request("/api/dashboard/weather"),

  getIncidents: () => request<Incident[]>("/api/incidents"),
  createIncident: (payload: {
    title: string;
    disaster_type: string;
    severity: SeverityLevel;
    location_name: string;
    latitude: number;
    longitude: number;
    hazard_notes?: string;
  }) => request<Incident>("/api/incidents", { method: "POST", body: JSON.stringify(payload) }),
  getAffectedZones: () => request<AffectedZone[]>("/api/affected-zones"),

  getRequests: () => request<EmergencyRequest[]>("/api/requests"),
  createRequest: (payload: {
    location_name: string;
    latitude: number;
    longitude: number;
    supply_category: SupplyCategory;
    quantity_requested: number;
    population_affected: number;
    urgency: SeverityLevel;
    auto_coordinate?: boolean;
  }) => request<EmergencyRequest>("/api/requests", { method: "POST", body: JSON.stringify(payload) }),
  updateRequest: (
    id: number,
    payload: {
      urgency?: SeverityLevel;
      quantity_requested?: number;
      population_affected?: number;
    }
  ) =>
    request<EmergencyRequest>(`/api/requests/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  reprioritiseRequests: () => request<EmergencyRequest[]>("/api/requests/reprioritise", { method: "POST" }),

  getSuppliers: () => request<Supplier[]>("/api/suppliers"),
  getWarehouses: () => request<Warehouse[]>("/api/warehouses"),
  getInventory: () => request<InventoryItem[]>("/api/inventory"),
  adjustInventory: (id: number, delta_total: number) =>
    request<InventoryItem>(`/api/inventory/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ delta_total }),
    }),
  setInventoryTotal: (id: number, total_quantity: number) =>
    request<InventoryItem>(`/api/inventory/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ total_quantity }),
    }),

  getVehicles: () => request<Vehicle[]>("/api/vehicles"),
  getDeliveries: () => request<Delivery[]>("/api/deliveries"),
  approveDelivery: (id: number, decision: "APPROVE" | "REJECT", approved_by = "Duty Operations Commander") =>
    request<Delivery>(`/api/deliveries/${id}/approve`, {
      method: "POST",
      body: JSON.stringify({ decision, approved_by }),
    }),
  approveAllDeliveries: (approved_by = "Duty Operations Commander") =>
    request<Delivery[]>("/api/deliveries/approve-all", {
      method: "POST",
      body: JSON.stringify({ decision: "APPROVE", approved_by }),
    }),

  getDisruptions: () => request<RoadDisruption[]>("/api/disruptions"),
  resolveDisruption: (id: number) =>
    request<RoadDisruption>(`/api/disruptions/${id}/resolve`, { method: "POST" }),
  getRoadSegments: () => request<RoadSegment[]>("/api/road-segments"),

  getAgentsStatus: () => request<AgentsStatusResponse>("/api/agents/status"),
  getAgentExecutions: (limit = 60) => request<AgentExecution[]>(`/api/agents/executions?limit=${limit}`),
  getAgentMessages: (limit = 60) => request<AgentMessage[]>(`/api/agents/messages?limit=${limit}`),
  runAgentWorkflow: (workflow_type = "INITIAL_RESPONSE") =>
    request("/api/agents/run", { method: "POST", body: JSON.stringify({ workflow_type }) }),

  startSimulation: (auto_approve = false) =>
    request("/api/simulation/start", { method: "POST", body: JSON.stringify({ auto_approve }) }),
  pauseSimulation: () => request("/api/simulation/pause", { method: "POST" }),
  resumeSimulation: () => request("/api/simulation/resume", { method: "POST" }),
  stepSimulation: () => request("/api/simulation/step", { method: "POST" }),
  simulateDisruption: (road_segment_id?: string) =>
    request("/api/simulation/disruption", {
      method: "POST",
      body: JSON.stringify(road_segment_id ? { road_segment_id } : {}),
    }),
  resetSimulation: () => request("/api/simulation/reset", { method: "POST" }),
};

export function createWebSocketConnection(onMessage: (event: string, data: unknown) => void): () => void {
  const isLocal =
    window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1";
  if (!isLocal) {
    // Serverless deployments (e.g. Vercel) use REST polling fallback instead of persistent WebSockets
    onMessage("ws_disconnected", {});
    return () => {};
  }

  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${protocol}//${window.location.host}/ws`;
  let socket: WebSocket | null = null;
  let closedByUser = false;
  let reconnectTimer: number | undefined;
  let pingTimer: number | undefined;

  const connect = () => {
    socket = new WebSocket(wsUrl);
    socket.onopen = () => {
      onMessage("ws_connected", {});
      pingTimer = window.setInterval(() => {
        if (socket?.readyState === WebSocket.OPEN) {
          socket.send("ping");
        }
      }, 25000);
    };
    socket.onmessage = (evt) => {
      try {
        const parsed = JSON.parse(evt.data);
        onMessage(parsed.event, parsed.data);
      } catch {
        // ignore non-json
      }
    };
    socket.onclose = () => {
      if (pingTimer) window.clearInterval(pingTimer);
      onMessage("ws_disconnected", {});
      if (!closedByUser) {
        reconnectTimer = window.setTimeout(connect, 2500);
      }
    };
  };

  connect();

  return () => {
    closedByUser = true;
    if (reconnectTimer) window.clearTimeout(reconnectTimer);
    if (pingTimer) window.clearInterval(pingTimer);
    socket?.close();
  };
}
