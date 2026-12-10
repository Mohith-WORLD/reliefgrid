export type SupplyCategory =
  | "drinking_water"
  | "food_packets"
  | "medicines"
  | "first_aid_kits"
  | "blankets"
  | "emergency_equipment";

export type SeverityLevel = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";

export interface WeatherPayload {
  source: string;
  is_simulated: boolean;
  latitude: number;
  longitude: number;
  temperature_c: number;
  precipitation_mm: number;
  rain_mm: number;
  wind_speed_kmh: number;
  weather_code: number;
  condition: string;
  atmospheric_risk: string;
  advisory: string;
  observed_at: string | null;
}

export interface DashboardStats {
  active_emergencies: number;
  affected_locations: number;
  pending_requests: number;
  total_available_supplies: number;
  total_reserved_supplies: number;
  active_vehicles: number;
  total_vehicles: number;
  active_deliveries: number;
  pending_approval_deliveries: number;
  completed_deliveries: number;
  active_disruptions: number;
  average_eta_minutes: number;
  llm_mode: string;
  simulation_running: boolean;
  simulation_paused: boolean;
  simulation_tick: number;
  weather_status: WeatherPayload | null;
}

export interface Incident {
  id: number;
  code: string;
  title: string;
  disaster_type: string;
  severity: string;
  status: string;
  location_name: string;
  latitude: number;
  longitude: number;
  weather_summary: string | null;
  weather_source: string;
  weather_payload: WeatherPayload | null;
  hazard_notes: string | null;
  is_simulated: boolean;
  created_at: string;
}

export interface AffectedZone {
  id: number;
  incident_id: number;
  code: string;
  name: string;
  zone_type: string;
  severity: string;
  center_lat: number;
  center_lng: number;
  radius_km: number;
  polygon_geojson: number[][] | null;
  population_affected: number;
  status: string;
  is_simulated: boolean;
  created_at: string;
}

export interface EmergencyRequest {
  id: number;
  request_code: string;
  incident_id: number;
  zone_id: number | null;
  location_name: string;
  latitude: number;
  longitude: number;
  supply_category: SupplyCategory;
  quantity_requested: number;
  quantity_allocated: number;
  population_affected: number;
  urgency: SeverityLevel;
  priority_score: number;
  priority_reasoning: string | null;
  status: string;
  is_simulated: boolean;
  created_at: string;
  updated_at: string;
  assigned_warehouse: string | null;
  assigned_vehicle: string | null;
}

export interface Supplier {
  id: number;
  code: string;
  name: string;
  contact_name: string;
  phone: string;
  location_name: string;
  latitude: number;
  longitude: number;
  supply_categories: string[];
  reliability_score: number;
  status: string;
}

export interface InventoryItem {
  id: number;
  warehouse_id: number;
  warehouse_code: string | null;
  warehouse_name: string | null;
  supply_category: string;
  item_name: string;
  unit: string;
  total_quantity: number;
  reserved_quantity: number;
  available_quantity: number;
  min_threshold: number;
  is_low_stock: boolean;
  updated_at: string;
}

export interface Warehouse {
  id: number;
  code: string;
  supplier_id: number | null;
  name: string;
  location_name: string;
  latitude: number;
  longitude: number;
  status: string;
  inventory_items: InventoryItem[];
}

export interface Vehicle {
  id: number;
  vehicle_code: string;
  name: string;
  category: string;
  capacity_units: number;
  current_lat: number;
  current_lng: number;
  home_warehouse_id: number | null;
  status: string;
  gps_source: string;
  speed_kmh: number;
  current_delivery_id: number | null;
  assigned_destination: string | null;
  delivery_status: string | null;
  eta_minutes: number | null;
  updated_at: string;
}

export interface RoutePlan {
  id: number;
  delivery_id: number;
  route_code: string;
  origin_lat: number;
  origin_lng: number;
  destination_lat: number;
  destination_lng: number;
  waypoints_json: number[][];
  road_segment_ids_json: string[];
  distance_km: number;
  estimated_duration_min: number;
  risk_score: number;
  risk_level: string;
  hazards_encountered_json: string[];
  routing_provider: string;
  is_active: boolean;
  version: number;
  advisory_note: string;
  created_at: string;
}

export interface DeliveryItem {
  id: number;
  inventory_id: number;
  supply_category: string;
  quantity_reserved: number;
  quantity_delivered: number;
  status: string;
}

export interface Delivery {
  id: number;
  order_code: string;
  request_id: number;
  warehouse_id: number;
  warehouse_code: string | null;
  warehouse_name: string | null;
  vehicle_id: number | null;
  vehicle_code: string | null;
  vehicle_name: string | null;
  destination_name: string;
  destination_lat: number;
  destination_lng: number;
  status: string;
  approval_status: string;
  approved_by: string | null;
  approved_at: string | null;
  eta_minutes: number;
  progress_pct: number;
  notes: string | null;
  created_at: string;
  completed_at: string | null;
  items: DeliveryItem[];
  active_route: RoutePlan | null;
}

export interface RoadDisruption {
  id: number;
  code: string;
  road_segment_id: string;
  road_name: string;
  disruption_type: string;
  severity: string;
  latitude: number;
  longitude: number;
  radius_km: number;
  description: string;
  is_active: boolean;
  is_simulated: boolean;
  created_at: string;
}

export interface RoadSegment {
  segment_id: string;
  road_name: string;
  from_node: string;
  to_node: string;
  length_km: number;
  mid_lat: number;
  mid_lng: number;
  geometry: number[][];
}

export interface AgentStatusCard {
  agent_name: string;
  display_name: string;
  responsibility: string;
  tools: string[];
  status: string;
  execution_mode: string;
  current_task: string;
  last_execution_time: string | null;
  latest_output: string;
  duration_ms: number;
  total_runs: number;
  last_run_id: string | null;
}

export interface AgentsStatusResponse {
  agents: AgentStatusCard[];
  graph_nodes: string[];
  graph_edges: { source: string; target: string; conditional: boolean }[];
}

export interface AgentExecution {
  id: number;
  run_id: string;
  agent_name: string;
  workflow_type: string;
  status: string;
  execution_mode: string;
  current_task: string;
  input_summary: string;
  output_summary: string;
  structured_output_json: Record<string, unknown> | null;
  error_message: string | null;
  duration_ms: number;
  started_at: string;
  completed_at: string;
}

export interface AgentMessage {
  id: number;
  run_id: string;
  sender_agent: string;
  recipient_agent: string;
  message_type: string;
  summary: string;
  payload_json: Record<string, unknown> | null;
  created_at: string;
}

export interface OperationalEvent {
  id: number;
  event_type: string;
  severity: string;
  title: string;
  description: string;
  entity_type: string | null;
  entity_id: string | null;
  data_source: string;
  created_at: string;
}
