from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


SupplyCategory = Literal[
    "drinking_water",
    "food_packets",
    "medicines",
    "first_aid_kits",
    "blankets",
    "emergency_equipment",
]

SeverityLevel = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


class IncidentCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    disaster_type: str = Field(default="FLOOD", max_length=64)
    severity: SeverityLevel = "HIGH"
    location_name: str = Field(..., min_length=2, max_length=150)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    hazard_notes: Optional[str] = None
    is_simulated: bool = True


class IncidentRead(BaseModel):
    id: int
    code: str
    title: str
    disaster_type: str
    severity: str
    status: str
    location_name: str
    latitude: float
    longitude: float
    weather_summary: Optional[str]
    weather_source: str
    weather_payload: Optional[Dict[str, Any]]
    hazard_notes: Optional[str]
    is_simulated: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AffectedZoneRead(BaseModel):
    id: int
    incident_id: int
    code: str
    name: str
    zone_type: str
    severity: str
    center_lat: float
    center_lng: float
    radius_km: float
    polygon_geojson: Optional[List[List[float]]]
    population_affected: int
    status: str
    is_simulated: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class EmergencyRequestCreate(BaseModel):
    incident_id: Optional[int] = None
    zone_id: Optional[int] = None
    location_name: str = Field(..., min_length=2, max_length=150)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    supply_category: SupplyCategory
    quantity_requested: int = Field(..., gt=0, le=100000)
    population_affected: int = Field(default=500, ge=1)
    urgency: SeverityLevel = "HIGH"
    is_simulated: bool = True
    auto_coordinate: bool = True


class EmergencyRequestUpdate(BaseModel):
    urgency: Optional[SeverityLevel] = None
    quantity_requested: Optional[int] = Field(default=None, gt=0)
    population_affected: Optional[int] = Field(default=None, ge=1)
    status: Optional[str] = None


class EmergencyRequestRead(BaseModel):
    id: int
    request_code: str
    incident_id: int
    zone_id: Optional[int]
    location_name: str
    latitude: float
    longitude: float
    supply_category: str
    quantity_requested: int
    quantity_allocated: int
    population_affected: int
    urgency: str
    priority_score: float
    priority_reasoning: Optional[str]
    status: str
    is_simulated: bool
    created_at: datetime
    updated_at: datetime
    assigned_warehouse: Optional[str] = None
    assigned_vehicle: Optional[str] = None

    model_config = {"from_attributes": True}


class InventoryAdjust(BaseModel):
    delta_total: Optional[int] = None
    total_quantity: Optional[int] = Field(default=None, ge=0)


class InventoryRead(BaseModel):
    id: int
    warehouse_id: int
    warehouse_code: Optional[str] = None
    warehouse_name: Optional[str] = None
    supply_category: str
    item_name: str
    unit: str
    total_quantity: int
    reserved_quantity: int
    available_quantity: int
    min_threshold: int
    is_low_stock: bool = False
    updated_at: datetime

    model_config = {"from_attributes": True}


class WarehouseRead(BaseModel):
    id: int
    code: str
    supplier_id: Optional[int]
    name: str
    location_name: str
    latitude: float
    longitude: float
    status: str
    inventory_items: List[InventoryRead] = []

    model_config = {"from_attributes": True}


class SupplierRead(BaseModel):
    id: int
    code: str
    name: str
    contact_name: str
    phone: str
    location_name: str
    latitude: float
    longitude: float
    supply_categories: List[str]
    reliability_score: float
    status: str

    model_config = {"from_attributes": True}


class VehicleRead(BaseModel):
    id: int
    vehicle_code: str
    name: str
    category: str
    capacity_units: int
    current_lat: float
    current_lng: float
    home_warehouse_id: Optional[int]
    status: str
    gps_source: str
    speed_kmh: float
    current_delivery_id: Optional[int]
    assigned_destination: Optional[str] = None
    delivery_status: Optional[str] = None
    eta_minutes: Optional[float] = None
    updated_at: datetime

    model_config = {"from_attributes": True}


class RouteRead(BaseModel):
    id: int
    delivery_id: int
    route_code: str
    origin_lat: float
    origin_lng: float
    destination_lat: float
    destination_lng: float
    waypoints_json: List[List[float]]
    road_segment_ids_json: List[str]
    distance_km: float
    estimated_duration_min: float
    risk_score: float
    risk_level: str
    hazards_encountered_json: List[str]
    routing_provider: str
    is_active: bool
    version: int
    advisory_note: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DeliveryItemRead(BaseModel):
    id: int
    inventory_id: int
    supply_category: str
    quantity_reserved: int
    quantity_delivered: int
    status: str

    model_config = {"from_attributes": True}


class DeliveryRead(BaseModel):
    id: int
    order_code: str
    request_id: int
    warehouse_id: int
    warehouse_code: Optional[str] = None
    warehouse_name: Optional[str] = None
    vehicle_id: Optional[int]
    vehicle_code: Optional[str] = None
    vehicle_name: Optional[str] = None
    destination_name: str
    destination_lat: float
    destination_lng: float
    status: str
    approval_status: str
    approved_by: Optional[str]
    approved_at: Optional[datetime]
    eta_minutes: float
    progress_pct: float
    notes: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]
    items: List[DeliveryItemRead] = []
    active_route: Optional[RouteRead] = None

    model_config = {"from_attributes": True}


class DispatchApprovalRequest(BaseModel):
    approved_by: str = Field(default="Duty Operations Commander", min_length=2, max_length=100)
    decision: Literal["APPROVE", "REJECT"] = "APPROVE"
    notes: Optional[str] = None


class RoadDisruptionCreate(BaseModel):
    road_segment_id: Optional[str] = None
    road_name: Optional[str] = None
    disruption_type: str = "FLOOD_SUBMERGED"
    severity: SeverityLevel = "CRITICAL"
    description: Optional[str] = None
    trigger_replan: bool = True


class RoadDisruptionRead(BaseModel):
    id: int
    code: str
    road_segment_id: str
    road_name: str
    disruption_type: str
    severity: str
    latitude: float
    longitude: float
    radius_km: float
    description: str
    is_active: bool
    is_simulated: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AgentExecutionRead(BaseModel):
    id: int
    run_id: str
    agent_name: str
    workflow_type: str
    status: str
    execution_mode: str
    current_task: str
    input_summary: str
    output_summary: str
    structured_output_json: Optional[Dict[str, Any]]
    error_message: Optional[str]
    duration_ms: int
    started_at: datetime
    completed_at: datetime

    model_config = {"from_attributes": True}


class AgentMessageRead(BaseModel):
    id: int
    run_id: str
    sender_agent: str
    recipient_agent: str
    message_type: str
    summary: str
    payload_json: Optional[Dict[str, Any]]
    created_at: datetime

    model_config = {"from_attributes": True}


class OperationalEventRead(BaseModel):
    id: int
    event_type: str
    severity: str
    title: str
    description: str
    entity_type: Optional[str]
    entity_id: Optional[str]
    data_source: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DashboardStatsRead(BaseModel):
    active_emergencies: int
    affected_locations: int
    pending_requests: int
    total_available_supplies: int
    total_reserved_supplies: int
    active_vehicles: int
    total_vehicles: int
    active_deliveries: int
    pending_approval_deliveries: int
    completed_deliveries: int
    active_disruptions: int
    average_eta_minutes: float
    llm_mode: str
    simulation_running: bool
    simulation_paused: bool
    simulation_tick: int
    weather_status: Optional[Dict[str, Any]] = None


class SimulationControlResponse(BaseModel):
    status: str
    simulation_running: bool
    simulation_paused: bool
    simulation_tick: int
    run_id: Optional[str] = None
    message: str
    details: Optional[Dict[str, Any]] = None

