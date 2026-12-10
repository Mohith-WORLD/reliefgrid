from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.runner import run_swarm_workflow
from app.database import get_db
from app.security import require_commander_access
from app.models import AffectedZone, Incident, OperationalEvent
from app.schemas import AffectedZoneRead, IncidentCreate, IncidentRead
from app.services.weather import fetch_weather_for_location
from app.websocket_manager import ws_manager

router = APIRouter(prefix="/api", tags=["Incidents & Zones"])


@router.get("/incidents", response_model=List[IncidentRead])
def list_incidents(db: Session = Depends(get_db)):
    return db.query(Incident).order_by(Incident.id.desc()).all()


@router.post("/incidents", response_model=IncidentRead, status_code=201, dependencies=[Depends(require_commander_access)])
async def create_incident(payload: IncidentCreate, db: Session = Depends(get_db)):
    count = db.query(Incident).count()
    code = f"INC-2026-{count + 1:03d}"
    weather = await fetch_weather_for_location(payload.latitude, payload.longitude)

    incident = Incident(
        code=code,
        title=payload.title,
        disaster_type=payload.disaster_type,
        severity=payload.severity,
        status="ACTIVE",
        location_name=payload.location_name,
        latitude=payload.latitude,
        longitude=payload.longitude,
        weather_summary=f"{weather['condition']} | {weather['precipitation_mm']}mm ({weather['source']})",
        weather_source=weather["source"],
        weather_payload=weather,
        hazard_notes=payload.hazard_notes,
        is_simulated=payload.is_simulated,
    )
    db.add(incident)
    db.flush()

    zone = AffectedZone(
        incident_id=incident.id,
        code=f"ZONE-{count + 1:03d}",
        name=f"{payload.location_name} Impact Zone",
        zone_type="FLOOD_PLAIN" if payload.disaster_type == "FLOOD" else "HAZARD_BUFFER",
        severity=payload.severity,
        center_lat=payload.latitude,
        center_lng=payload.longitude,
        radius_km=1.6,
        population_affected=4500,
        status="ACTIVE",
        is_simulated=payload.is_simulated,
    )
    db.add(zone)

    db.add(
        OperationalEvent(
            event_type="DISASTER_ALERT",
            severity="CRITICAL" if payload.severity in {"CRITICAL", "HIGH"} else "WARNING",
            title=f"New Incident Reported: {incident.title}",
            description=f"Location: {payload.location_name}. Weather: {incident.weather_summary}",
            entity_type="incident",
            entity_id=incident.code,
            data_source="SIMULATED" if payload.is_simulated else "OPERATIONAL_DB",
        )
    )
    db.commit()
    db.refresh(incident)

    await ws_manager.broadcast(
        "incident_created",
        {"id": incident.id, "code": incident.code, "title": incident.title, "severity": incident.severity},
    )
    return incident


@router.get("/affected-zones", response_model=List[AffectedZoneRead])
def list_affected_zones(db: Session = Depends(get_db)):
    return db.query(AffectedZone).order_by(AffectedZone.id.desc()).all()


@router.post("/incidents/{incident_id}/assess", dependencies=[Depends(require_commander_access)])
async def assess_incident_with_swarm(incident_id: int, db: Session = Depends(get_db)):
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    return await run_swarm_workflow(db=db, workflow_type="INITIAL_RESPONSE", incident_id=incident_id)
