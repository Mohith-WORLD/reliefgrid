from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    disaster_type: Mapped[str] = mapped_column(String(64), default="FLOOD")
    severity: Mapped[str] = mapped_column(String(32), default="HIGH")
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE")
    location_name: Mapped[str] = mapped_column(String(150))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    weather_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    weather_source: Mapped[str] = mapped_column(String(64), default="simulated_fallback")
    weather_payload: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    hazard_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    affected_zones: Mapped[List["AffectedZone"]] = relationship(
        back_populates="incident", cascade="all, delete-orphan"
    )
    emergency_requests: Mapped[List["EmergencyRequest"]] = relationship(
        back_populates="incident", cascade="all, delete-orphan"
    )


class AffectedZone(Base):
    __tablename__ = "affected_zones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(150))
    zone_type: Mapped[str] = mapped_column(String(64), default="FLOOD_PLAIN")
    severity: Mapped[str] = mapped_column(String(32), default="HIGH")
    center_lat: Mapped[float] = mapped_column(Float)
    center_lng: Mapped[float] = mapped_column(Float)
    radius_km: Mapped[float] = mapped_column(Float, default=1.5)
    polygon_geojson: Mapped[Optional[List[List[float]]]] = mapped_column(JSON, nullable=True)
    population_affected: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE")
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    incident: Mapped["Incident"] = relationship(back_populates="affected_zones")
    requests: Mapped[List["EmergencyRequest"]] = relationship(back_populates="zone")


class EmergencyRequest(Base):
    __tablename__ = "emergency_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    request_code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), index=True)
    zone_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("affected_zones.id", ondelete="SET NULL"), nullable=True
    )
    location_name: Mapped[str] = mapped_column(String(150))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    supply_category: Mapped[str] = mapped_column(String(64), index=True)
    quantity_requested: Mapped[int] = mapped_column(Integer)
    quantity_allocated: Mapped[int] = mapped_column(Integer, default=0)
    population_affected: Mapped[int] = mapped_column(Integer, default=500)
    urgency: Mapped[str] = mapped_column(String(32), default="HIGH")
    priority_score: Mapped[float] = mapped_column(Float, default=0.0)
    priority_reasoning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(48), default="PENDING", index=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    incident: Mapped["Incident"] = relationship(back_populates="emergency_requests")
    zone: Mapped[Optional["AffectedZone"]] = relationship(back_populates="requests")
    deliveries: Mapped[List["Delivery"]] = relationship(back_populates="request")


class Supplier(Base):
    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(150))
    contact_name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(64))
    location_name: Mapped[str] = mapped_column(String(150))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    supply_categories: Mapped[List[str]] = mapped_column(JSON, default=list)
    reliability_score: Mapped[float] = mapped_column(Float, default=0.95)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    warehouses: Mapped[List["Warehouse"]] = relationship(back_populates="supplier")


class Warehouse(Base):
    __tablename__ = "warehouses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    supplier_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(150))
    location_name: Mapped[str] = mapped_column(String(150))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(32), default="OPERATIONAL")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    supplier: Mapped[Optional["Supplier"]] = relationship(back_populates="warehouses")
    inventory_items: Mapped[List["Inventory"]] = relationship(
        back_populates="warehouse", cascade="all, delete-orphan"
    )
    vehicles: Mapped[List["Vehicle"]] = relationship(back_populates="home_warehouse")
    deliveries: Mapped[List["Delivery"]] = relationship(back_populates="warehouse")


class Inventory(Base):
    __tablename__ = "inventory"
    __table_args__ = (
        CheckConstraint("total_quantity >= 0", name="ck_inventory_total_nonneg"),
        CheckConstraint("reserved_quantity >= 0", name="ck_inventory_reserved_nonneg"),
        CheckConstraint("available_quantity >= 0", name="ck_inventory_available_nonneg"),
        CheckConstraint("reserved_quantity <= total_quantity", name="ck_inventory_reserved_le_total"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="CASCADE"), index=True)
    supply_category: Mapped[str] = mapped_column(String(64), index=True)
    item_name: Mapped[str] = mapped_column(String(150))
    unit: Mapped[str] = mapped_column(String(32), default="units")
    total_quantity: Mapped[int] = mapped_column(Integer, default=0)
    reserved_quantity: Mapped[int] = mapped_column(Integer, default=0)
    available_quantity: Mapped[int] = mapped_column(Integer, default=0)
    min_threshold: Mapped[int] = mapped_column(Integer, default=100)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    warehouse: Mapped["Warehouse"] = relationship(back_populates="inventory_items")
    delivery_items: Mapped[List["DeliveryItem"]] = relationship(back_populates="inventory")


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(150))
    category: Mapped[str] = mapped_column(String(48), index=True)
    capacity_units: Mapped[int] = mapped_column(Integer)
    current_lat: Mapped[float] = mapped_column(Float)
    current_lng: Mapped[float] = mapped_column(Float)
    home_warehouse_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), default="AVAILABLE", index=True)
    gps_source: Mapped[str] = mapped_column(String(48), default="simulated_gps")
    speed_kmh: Mapped[float] = mapped_column(Float, default=38.0)
    current_delivery_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    home_warehouse: Mapped[Optional["Warehouse"]] = relationship(back_populates="vehicles")
    deliveries: Mapped[List["Delivery"]] = relationship(back_populates="vehicle")


class Delivery(Base):
    __tablename__ = "deliveries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    order_code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("emergency_requests.id", ondelete="CASCADE"), index=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="CASCADE"), index=True)
    vehicle_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    destination_name: Mapped[str] = mapped_column(String(150))
    destination_lat: Mapped[float] = mapped_column(Float)
    destination_lng: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(48), default="PENDING_APPROVAL", index=True)
    approval_status: Mapped[str] = mapped_column(String(32), default="PENDING", index=True)
    approved_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    eta_minutes: Mapped[float] = mapped_column(Float, default=0.0)
    progress_pct: Mapped[float] = mapped_column(Float, default=0.0)
    simulation_tick_count: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    request: Mapped["EmergencyRequest"] = relationship(back_populates="deliveries")
    warehouse: Mapped["Warehouse"] = relationship(back_populates="deliveries")
    vehicle: Mapped[Optional["Vehicle"]] = relationship(back_populates="deliveries")
    items: Mapped[List["DeliveryItem"]] = relationship(
        back_populates="delivery", cascade="all, delete-orphan"
    )
    routes: Mapped[List["Route"]] = relationship(
        back_populates="delivery", cascade="all, delete-orphan"
    )


class DeliveryItem(Base):
    __tablename__ = "delivery_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    delivery_id: Mapped[int] = mapped_column(ForeignKey("deliveries.id", ondelete="CASCADE"), index=True)
    inventory_id: Mapped[int] = mapped_column(ForeignKey("inventory.id", ondelete="CASCADE"), index=True)
    supply_category: Mapped[str] = mapped_column(String(64))
    quantity_reserved: Mapped[int] = mapped_column(Integer)
    quantity_delivered: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="RESERVED")

    delivery: Mapped["Delivery"] = relationship(back_populates="items")
    inventory: Mapped["Inventory"] = relationship(back_populates="delivery_items")


class Route(Base):
    __tablename__ = "routes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    delivery_id: Mapped[int] = mapped_column(ForeignKey("deliveries.id", ondelete="CASCADE"), index=True)
    route_code: Mapped[str] = mapped_column(String(48), index=True)
    origin_lat: Mapped[float] = mapped_column(Float)
    origin_lng: Mapped[float] = mapped_column(Float)
    destination_lat: Mapped[float] = mapped_column(Float)
    destination_lng: Mapped[float] = mapped_column(Float)
    waypoints_json: Mapped[List[List[float]]] = mapped_column(JSON, default=list)
    road_segment_ids_json: Mapped[List[str]] = mapped_column(JSON, default=list)
    distance_km: Mapped[float] = mapped_column(Float, default=0.0)
    estimated_duration_min: Mapped[float] = mapped_column(Float, default=0.0)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    risk_level: Mapped[str] = mapped_column(String(32), default="LOW")
    hazards_encountered_json: Mapped[List[str]] = mapped_column(JSON, default=list)
    routing_provider: Mapped[str] = mapped_column(String(64), default="networkx_hazard_avoidance")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    advisory_note: Mapped[str] = mapped_column(
        String(255),
        default="Risk-aware planning recommendation; route conditions remain dynamic and are not guaranteed safe.",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    delivery: Mapped["Delivery"] = relationship(back_populates="routes")


class RoadDisruption(Base):
    __tablename__ = "road_disruptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    road_segment_id: Mapped[str] = mapped_column(String(64), index=True)
    road_name: Mapped[str] = mapped_column(String(150))
    disruption_type: Mapped[str] = mapped_column(String(64), default="FLOOD_SUBMERGED")
    severity: Mapped[str] = mapped_column(String(32), default="CRITICAL")
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    radius_km: Mapped[float] = mapped_column(Float, default=0.5)
    description: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AgentExecution(Base):
    __tablename__ = "agent_executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    agent_name: Mapped[str] = mapped_column(String(64), index=True)
    workflow_type: Mapped[str] = mapped_column(String(64), default="INITIAL_RESPONSE")
    status: Mapped[str] = mapped_column(String(32), default="SUCCESS")
    execution_mode: Mapped[str] = mapped_column(String(48), default="DETERMINISTIC_FALLBACK")
    current_task: Mapped[str] = mapped_column(String(200))
    input_summary: Mapped[str] = mapped_column(Text)
    output_summary: Mapped[str] = mapped_column(Text)
    structured_output_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AgentMessage(Base):
    __tablename__ = "agent_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    sender_agent: Mapped[str] = mapped_column(String(64), index=True)
    recipient_agent: Mapped[str] = mapped_column(String(64), index=True)
    message_type: Mapped[str] = mapped_column(String(64))
    summary: Mapped[str] = mapped_column(Text)
    payload_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class OperationalEvent(Base):
    __tablename__ = "operational_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    severity: Mapped[str] = mapped_column(String(32), default="INFO")
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    entity_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    data_source: Mapped[str] = mapped_column(String(48), default="SIMULATED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
