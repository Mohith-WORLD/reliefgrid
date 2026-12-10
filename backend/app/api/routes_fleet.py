from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Delivery, Vehicle
from app.schemas import VehicleRead

router = APIRouter(prefix="/api/vehicles", tags=["Fleet"])


@router.get("", response_model=List[VehicleRead])
def list_vehicles(db: Session = Depends(get_db)):
    vehicles = db.query(Vehicle).order_by(Vehicle.vehicle_code.asc()).all()
    results: List[VehicleRead] = []
    for v in vehicles:
        item = VehicleRead.model_validate(v)
        if v.current_delivery_id:
            delivery = db.query(Delivery).filter(Delivery.id == v.current_delivery_id).first()
            if delivery:
                item.assigned_destination = delivery.destination_name
                item.delivery_status = delivery.status
                item.eta_minutes = delivery.eta_minutes
        results.append(item)
    return results
