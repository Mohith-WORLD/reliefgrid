from app.agents.tools import tool_assign_vehicles_to_allocations, tool_discover_and_reserve_inventory
from app.models import Delivery, DeliveryItem, EmergencyRequest, Incident, Inventory, Vehicle
from app.services.simulation import approve_delivery_dispatch


def test_inventory_cannot_overallocate_and_reject_releases_stock(db_session, client):
    inc = Incident(
        code="INC-INV-01",
        title="Inventory Constraint Test",
        disaster_type="FLOOD",
        severity="HIGH",
        status="ACTIVE",
        location_name="Uppal",
        latitude=17.4058,
        longitude=78.5591,
    )
    db_session.add(inc)
    db_session.flush()

    # Request way more emergency_equipment than any single warehouse holds (max at W-01 is 450)
    req = EmergencyRequest(
        request_code="REQ-INV-01",
        incident_id=inc.id,
        location_name="Chaderghat",
        latitude=17.3735,
        longitude=78.4975,
        supply_category="emergency_equipment",
        quantity_requested=2000,
        population_affected=1000,
        urgency="HIGH",
        status="PENDING",
    )
    db_session.add(req)
    db_session.commit()

    prioritized = [
        {
            "request_id": req.id,
            "request_code": req.request_code,
            "location_name": req.location_name,
            "latitude": req.latitude,
            "longitude": req.longitude,
            "supply_category": "emergency_equipment",
            "quantity_remaining": 2000,
        }
    ]

    res = tool_discover_and_reserve_inventory(db_session, prioritized)
    db_session.commit()

    assert len(res["allocations"]) == 1
    alloc = res["allocations"][0]
    inv = db_session.query(Inventory).filter(Inventory.id == alloc["inventory_id"]).first()
    assert alloc["quantity_allocated"] <= inv.total_quantity
    assert inv.available_quantity == inv.total_quantity - inv.reserved_quantity
    assert inv.available_quantity >= 0

    # Attempting via API to reduce total_quantity below reserved_quantity must fail with 400
    bad_patch = client.patch(f"/api/inventory/{inv.id}", json={"total_quantity": inv.reserved_quantity - 1})
    assert bad_patch.status_code == 400

    # Test vehicle assignment capacity & non-overlap
    assignments = tool_assign_vehicles_to_allocations(db_session, res["allocations"])
    assert len(assignments) == 1
    veh_id = assignments[0]["vehicle_id"]
    veh = db_session.query(Vehicle).filter(Vehicle.id == veh_id).first()
    assert veh.status == "ASSIGNED"

    # Creating a delivery and rejecting it must release stock & vehicle
    delivery = Delivery(
        order_code="ORD-REJ-01",
        request_id=req.id,
        warehouse_id=alloc["warehouse_id"],
        vehicle_id=veh_id,
        destination_name=req.location_name,
        destination_lat=req.latitude,
        destination_lng=req.longitude,
        status="PENDING_APPROVAL",
        approval_status="PENDING",
    )
    db_session.add(delivery)
    db_session.flush()
    db_session.add(
        DeliveryItem(
            delivery_id=delivery.id,
            inventory_id=inv.id,
            supply_category="emergency_equipment",
            quantity_reserved=alloc["quantity_allocated"],
            status="RESERVED",
        )
    )
    db_session.commit()

    approve_delivery_dispatch(db_session, delivery.id, approved_by="Tester", decision="REJECT")
    db_session.commit()
    db_session.refresh(inv)
    db_session.refresh(veh)

    assert inv.reserved_quantity == 0
    assert inv.available_quantity == inv.total_quantity
    assert veh.status == "AVAILABLE"
    assert veh.current_delivery_id is None
