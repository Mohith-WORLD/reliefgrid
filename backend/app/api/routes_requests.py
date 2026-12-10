from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.runner import run_swarm_workflow
from app.agents.tools import tool_prioritize_emergency_requests
from app.database import get_db
from app.security import require_commander_access
from app.models import AffectedZone, Delivery, EmergencyRequest, Incident, OperationalEvent, Vehicle, Warehouse
from app.schemas import EmergencyRequestCreate, EmergencyRequestRead, EmergencyRequestUpdate
from app.websocket_manager import ws_manager

router = APIRouter(prefix="/api/requests", tags=["Emergency Requests"])


def _enrich_request(req: EmergencyRequest, db: Session) -> EmergencyRequestRead:
    delivery = (
        db.query(Delivery)
        .filter(Delivery.request_id == req.id)
        .order_by(Delivery.id.desc())
        .first()
    )
    wh_code = None
    veh_code = None
    if delivery:
        wh = db.query(Warehouse).filter(Warehouse.id == delivery.warehouse_id).first()
        wh_code = wh.code if wh else None
        if delivery.vehicle_id:
            veh = db.query(Vehicle).filter(Vehicle.id == delivery.vehicle_id).first()
            veh_code = veh.vehicle_code if veh else None

    data = EmergencyRequestRead.model_validate(req)
    data.assigned_warehouse = wh_code
    data.assigned_vehicle = veh_code
    return data


@router.get("", response_model=List[EmergencyRequestRead])
def list_requests(db: Session = Depends(get_db)):
    reqs = db.query(EmergencyRequest).order_by(EmergencyRequest.priority_score.desc(), EmergencyRequest.id.desc()).all()
    return [_enrich_request(r, db) for r in reqs]


@router.post("", response_model=EmergencyRequestRead, status_code=201, dependencies=[Depends(require_commander_access)])
async def create_request(payload: EmergencyRequestCreate, db: Session = Depends(get_db)):
    incident_id = payload.incident_id
    if incident_id is None:
        inc = db.query(Incident).filter(Incident.status == "ACTIVE").order_by(Incident.id.desc()).first()
        if not inc:
            inc = Incident(
                code="INC-2026-AUTO",
                title="Active Regional Flood Response",
                disaster_type="FLOOD",
                severity=payload.urgency,
                status="ACTIVE",
                location_name=payload.location_name,
                latitude=payload.latitude,
                longitude=payload.longitude,
                is_simulated=payload.is_simulated,
            )
            db.add(inc)
            db.flush()
        incident_id = inc.id

    count = db.query(EmergencyRequest).count()
    code = f"REQ-{count + 1:03d}"

    req = EmergencyRequest(
        request_code=code,
        incident_id=incident_id,
        zone_id=payload.zone_id,
        location_name=payload.location_name,
        latitude=payload.latitude,
        longitude=payload.longitude,
        supply_category=payload.supply_category,
        quantity_requested=payload.quantity_requested,
        quantity_allocated=0,
        population_affected=payload.population_affected,
        urgency=payload.urgency,
        status="PENDING",
        is_simulated=payload.is_simulated,
    )
    db.add(req)
    db.add(
        OperationalEvent(
            event_type="REQUEST_CREATED",
            severity="WARNING" if payload.urgency in {"CRITICAL", "HIGH"} else "INFO",
            title=f"Emergency Request {code}: {payload.supply_category}",
            description=(
                f"{payload.quantity_requested} units requested for {payload.location_name} "
                f"({payload.population_affected} affected, urgency={payload.urgency})."
            ),
            entity_type="request",
            entity_id=code,
            data_source="SIMULATED" if payload.is_simulated else "OPERATIONAL_DB",
        )
    )
    db.commit()
    db.refresh(req)

    await ws_manager.broadcast(
        "request_created",
        {"id": req.id, "request_code": req.request_code, "location_name": req.location_name},
    )

    if payload.auto_coordinate:
        await run_swarm_workflow(db=db, workflow_type="NEW_REQUEST", incident_id=incident_id)
        db.refresh(req)

    return _enrich_request(req, db)


@router.patch("/{request_id}", response_model=EmergencyRequestRead, dependencies=[Depends(require_commander_access)])
def update_request(request_id: int, payload: EmergencyRequestUpdate, db: Session = Depends(get_db)):
    req = db.query(EmergencyRequest).filter(EmergencyRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Emergency request not found")

    if payload.urgency is not None:
        req.urgency = payload.urgency
    if payload.quantity_requested is not None:
        if payload.quantity_requested < req.quantity_allocated:
            raise HTTPException(
                status_code=400,
                detail="quantity_requested cannot be less than already allocated quantity.",
            )
        req.quantity_requested = payload.quantity_requested
    if payload.population_affected is not None:
        req.population_affected = payload.population_affected
    if payload.status is not None:
        req.status = payload.status

    db.commit()
    db.refresh(req)
    return _enrich_request(req, db)


@router.post("/reprioritise", response_model=List[EmergencyRequestRead], dependencies=[Depends(require_commander_access)])
def reprioritise_requests(db: Session = Depends(get_db)):
    zones = [
        {
            "id": z.id,
            "code": z.code,
            "name": z.name,
            "severity": z.severity,
            "center_lat": z.center_lat,
            "center_lng": z.center_lng,
            "radius_km": z.radius_km,
        }
        for z in db.query(AffectedZone).filter(AffectedZone.status == "ACTIVE").all()
    ]
    tool_prioritize_emergency_requests(db, zones)
    db.commit()
    reqs = db.query(EmergencyRequest).order_by(EmergencyRequest.priority_score.desc()).all()
    return [_enrich_request(r, db) for r in reqs]
