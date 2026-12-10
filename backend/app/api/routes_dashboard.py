from typing import List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AffectedZone,
    Delivery,
    EmergencyRequest,
    Incident,
    Inventory,
    OperationalEvent,
    RoadDisruption,
    Vehicle,
)
from app.schemas import DashboardStatsRead, OperationalEventRead
from app.services.llm import current_llm_mode_label
from app.services.simulation import sim_controller
from app.services.weather import fetch_weather_for_location

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/stats", response_model=DashboardStatsRead)
async def get_dashboard_stats(db: Session = Depends(get_db)):
    active_emergencies = db.query(Incident).filter(Incident.status == "ACTIVE").count()
    affected_locations = db.query(AffectedZone).filter(AffectedZone.status == "ACTIVE").count()
    pending_requests = (
        db.query(EmergencyRequest)
        .filter(EmergencyRequest.status.in_(["PENDING", "ANALYSED", "ALLOCATED", "PARTIAL", "DISPATCH_PENDING_APPROVAL"]))
        .count()
    )

    inventories = db.query(Inventory).all()
    total_available = sum(i.available_quantity for i in inventories)
    total_reserved = sum(i.reserved_quantity for i in inventories)

    total_vehicles = db.query(Vehicle).count()
    active_vehicles = db.query(Vehicle).filter(Vehicle.status.in_(["ASSIGNED", "EN_ROUTE"])).count()

    active_deliveries_list = (
        db.query(Delivery).filter(Delivery.status.in_(["IN_TRANSIT", "REROUTED", "APPROVED"])).all()
    )
    pending_approval_deliveries = db.query(Delivery).filter(Delivery.approval_status == "PENDING").count()
    completed_deliveries = db.query(Delivery).filter(Delivery.status == "COMPLETED").count()
    active_disruptions = db.query(RoadDisruption).filter(RoadDisruption.is_active.is_(True)).count()

    eta_values = [d.eta_minutes for d in active_deliveries_list if d.eta_minutes > 0]
    if not eta_values:
        pending_dels = db.query(Delivery).filter(Delivery.status == "PENDING_APPROVAL").all()
        eta_values = [d.eta_minutes for d in pending_dels if d.eta_minutes > 0]
    avg_eta = round(sum(eta_values) / len(eta_values), 1) if eta_values else 0.0

    latest_inc = db.query(Incident).filter(Incident.status == "ACTIVE").order_by(Incident.id.desc()).first()
    weather_status = latest_inc.weather_payload if latest_inc and latest_inc.weather_payload else None

    return DashboardStatsRead(
        active_emergencies=active_emergencies,
        affected_locations=affected_locations,
        pending_requests=pending_requests,
        total_available_supplies=total_available,
        total_reserved_supplies=total_reserved,
        active_vehicles=active_vehicles,
        total_vehicles=total_vehicles,
        active_deliveries=len(active_deliveries_list),
        pending_approval_deliveries=pending_approval_deliveries,
        completed_deliveries=completed_deliveries,
        active_disruptions=active_disruptions,
        average_eta_minutes=avg_eta,
        llm_mode=current_llm_mode_label(),
        simulation_running=sim_controller.running,
        simulation_paused=sim_controller.paused,
        simulation_tick=sim_controller.tick_count,
        weather_status=weather_status,
    )


@router.get("/events", response_model=List[OperationalEventRead])
def get_operational_events(
    limit: int = Query(default=40, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return (
        db.query(OperationalEvent)
        .order_by(OperationalEvent.id.desc())
        .limit(limit)
        .all()
    )


@router.get("/weather")
async def get_weather_snapshot(
    latitude: float = Query(default=17.3850),
    longitude: float = Query(default=78.4867),
):
    return await fetch_weather_for_location(latitude, longitude, simulated_override=False)
