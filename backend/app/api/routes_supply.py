from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import require_commander_access
from app.models import Inventory, OperationalEvent, Supplier, Warehouse
from app.schemas import InventoryAdjust, InventoryRead, SupplierRead, WarehouseRead
from app.websocket_manager import ws_manager

router = APIRouter(prefix="/api", tags=["Supply Chain"])


def _to_inventory_read(inv: Inventory, wh: Warehouse) -> InventoryRead:
    return InventoryRead(
        id=inv.id,
        warehouse_id=inv.warehouse_id,
        warehouse_code=wh.code,
        warehouse_name=wh.name,
        supply_category=inv.supply_category,
        item_name=inv.item_name,
        unit=inv.unit,
        total_quantity=inv.total_quantity,
        reserved_quantity=inv.reserved_quantity,
        available_quantity=inv.available_quantity,
        min_threshold=inv.min_threshold,
        is_low_stock=inv.available_quantity <= inv.min_threshold,
        updated_at=inv.updated_at,
    )


@router.get("/suppliers", response_model=List[SupplierRead])
def list_suppliers(db: Session = Depends(get_db)):
    return db.query(Supplier).order_by(Supplier.code.asc()).all()


@router.get("/warehouses", response_model=List[WarehouseRead])
def list_warehouses(db: Session = Depends(get_db)):
    warehouses = db.query(Warehouse).order_by(Warehouse.code.asc()).all()
    result: List[WarehouseRead] = []
    for wh in warehouses:
        items = [_to_inventory_read(inv, wh) for inv in wh.inventory_items]
        result.append(
            WarehouseRead(
                id=wh.id,
                code=wh.code,
                supplier_id=wh.supplier_id,
                name=wh.name,
                location_name=wh.location_name,
                latitude=wh.latitude,
                longitude=wh.longitude,
                status=wh.status,
                inventory_items=items,
            )
        )
    return result


@router.get("/inventory", response_model=List[InventoryRead])
def list_inventory(db: Session = Depends(get_db)):
    rows = db.query(Inventory, Warehouse).join(Warehouse, Inventory.warehouse_id == Warehouse.id).all()
    return [_to_inventory_read(inv, wh) for inv, wh in rows]


@router.patch("/inventory/{inventory_id}", response_model=InventoryRead, dependencies=[Depends(require_commander_access)])
async def adjust_inventory(inventory_id: int, payload: InventoryAdjust, db: Session = Depends(get_db)):
    inv = db.query(Inventory).filter(Inventory.id == inventory_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Inventory record not found")

    if payload.total_quantity is not None:
        new_total = payload.total_quantity
    elif payload.delta_total is not None:
        new_total = inv.total_quantity + payload.delta_total
    else:
        raise HTTPException(status_code=400, detail="Provide total_quantity or delta_total")

    if new_total < inv.reserved_quantity:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot reduce total stock ({new_total}) below reserved quantity ({inv.reserved_quantity}).",
        )

    inv.total_quantity = new_total
    inv.available_quantity = new_total - inv.reserved_quantity
    wh = db.query(Warehouse).filter(Warehouse.id == inv.warehouse_id).first()

    db.add(
        OperationalEvent(
            event_type="INVENTORY_ADJUSTED",
            severity="INFO",
            title=f"Inventory Updated at {wh.code if wh else 'Warehouse'}",
            description=f"{inv.item_name} total={inv.total_quantity}, available={inv.available_quantity}, reserved={inv.reserved_quantity}.",
            entity_type="inventory",
            entity_id=str(inv.id),
            data_source="OPERATIONAL_DB",
        )
    )
    db.commit()
    db.refresh(inv)

    await ws_manager.broadcast("inventory_updated", {"inventory_id": inv.id, "available": inv.available_quantity})
    return _to_inventory_read(inv, wh)
