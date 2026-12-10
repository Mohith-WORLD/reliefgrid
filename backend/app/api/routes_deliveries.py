from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import require_commander_access
from app.models import Delivery, RoadDisruption, Route, Vehicle, Warehouse
from app.schemas import (
    DeliveryItemRead,
    DeliveryRead,
    DispatchApprovalRequest,
    RoadDisruptionCreate,
    RoadDisruptionRead,
    RouteRead,
)
from app.services.routing import list_road_segments_catalog
from app.services.simulation import approve_delivery_dispatch, trigger_road_disruption_and_replan
from app.websocket_manager import ws_manager

router = APIRouter(prefix="/api", tags=["Deliveries, Routes & Disruptions"])


def _to_delivery_read(d: Delivery, db: Session) -> DeliveryRead:
    wh = db.query(Warehouse).filter(Warehouse.id == d.warehouse_id).first()
    veh = db.query(Vehicle).filter(Vehicle.id == d.vehicle_id).first() if d.vehicle_id else None
    active_route = (
        db.query(Route)
        .filter(Route.delivery_id == d.id, Route.is_active.is_(True))
        .order_by(Route.version.desc())
        .first()
    )
    return DeliveryRead(
        id=d.id,
        order_code=d.order_code,
        request_id=d.request_id,
        warehouse_id=d.warehouse_id,
        warehouse_code=wh.code if wh else None,
        warehouse_name=wh.name if wh else None,
        vehicle_id=d.vehicle_id,
        vehicle_code=veh.vehicle_code if veh else None,
        vehicle_name=veh.name if veh else None,
        destination_name=d.destination_name,
        destination_lat=d.destination_lat,
        destination_lng=d.destination_lng,
        status=d.status,
        approval_status=d.approval_status,
        approved_by=d.approved_by,
        approved_at=d.approved_at,
        eta_minutes=d.eta_minutes,
        progress_pct=d.progress_pct,
        notes=d.notes,
        created_at=d.created_at,
        completed_at=d.completed_at,
        items=[DeliveryItemRead.model_validate(i) for i in d.items],
        active_route=RouteRead.model_validate(active_route) if active_route else None,
    )


@router.get("/deliveries", response_model=List[DeliveryRead])
def list_deliveries(db: Session = Depends(get_db)):
    deliveries = db.query(Delivery).order_by(Delivery.id.desc()).all()
    return [_to_delivery_read(d, db) for d in deliveries]


@router.post("/deliveries/{delivery_id}/approve", response_model=DeliveryRead, dependencies=[Depends(require_commander_access)])
async def approve_delivery(
    delivery_id: int,
    payload: DispatchApprovalRequest,
    db: Session = Depends(get_db),
):
    try:
        delivery = approve_delivery_dispatch(
            db=db,
            delivery_id=delivery_id,
            approved_by=payload.approved_by,
            decision=payload.decision,
            notes=payload.notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    db.commit()
    db.refresh(delivery)

    await ws_manager.broadcast(
        "delivery_status_changed",
        {
            "delivery_id": delivery.id,
            "order_code": delivery.order_code,
            "status": delivery.status,
            "approval_status": delivery.approval_status,
        },
    )
    return _to_delivery_read(delivery, db)


@router.post("/deliveries/approve-all", response_model=List[DeliveryRead], dependencies=[Depends(require_commander_access)])
async def approve_all_pending_deliveries(
    payload: DispatchApprovalRequest,
    db: Session = Depends(get_db),
):
    pending = db.query(Delivery).filter(Delivery.approval_status == "PENDING").all()
    approved: List[DeliveryRead] = []
    for d in pending:
        approve_delivery_dispatch(
            db=db,
            delivery_id=d.id,
            approved_by=payload.approved_by,
            decision="APPROVE",
            notes=payload.notes,
        )
    db.commit()
    for d in pending:
        db.refresh(d)
        approved.append(_to_delivery_read(d, db))

    if approved:
        await ws_manager.broadcast(
            "delivery_status_changed",
            {"approved_count": len(approved), "orders": [a.order_code for a in approved]},
        )
    return approved


@router.get("/routes", response_model=List[RouteRead])
def list_routes(active_only: bool = False, db: Session = Depends(get_db)):
    q = db.query(Route)
    if active_only:
        q = q.filter(Route.is_active.is_(True))
    return q.order_by(Route.id.desc()).all()


@router.get("/road-segments")
def get_road_segments():
    return list_road_segments_catalog()


@router.get("/disruptions", response_model=List[RoadDisruptionRead])
def list_disruptions(db: Session = Depends(get_db)):
    return db.query(RoadDisruption).order_by(RoadDisruption.id.desc()).all()


@router.post("/disruptions", dependencies=[Depends(require_commander_access)])
async def create_disruption(payload: RoadDisruptionCreate, db: Session = Depends(get_db)):
    return await trigger_road_disruption_and_replan(
        db=db,
        road_segment_id=payload.road_segment_id,
        road_name=payload.road_name,
        disruption_type=payload.disruption_type,
        severity=payload.severity,
        description=payload.description,
        trigger_replan=payload.trigger_replan,
    )


@router.post("/disruptions/{disruption_id}/resolve", response_model=RoadDisruptionRead, dependencies=[Depends(require_commander_access)])
async def resolve_disruption(disruption_id: int, db: Session = Depends(get_db)):
    dis = db.query(RoadDisruption).filter(RoadDisruption.id == disruption_id).first()
    if not dis:
        raise HTTPException(status_code=404, detail="Disruption not found")
    dis.is_active = False
    dis.resolved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(dis)
    await ws_manager.broadcast("road_disruption_resolved", {"id": dis.id, "code": dis.code})
    return dis
