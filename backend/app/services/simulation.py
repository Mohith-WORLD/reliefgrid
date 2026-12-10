import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.agents.runner import run_swarm_workflow
from app.database import SessionLocal
from app.models import (
    AffectedZone,
    AgentExecution,
    AgentMessage,
    Delivery,
    DeliveryItem,
    EmergencyRequest,
    Incident,
    Inventory,
    OperationalEvent,
    RoadDisruption,
    Route,
    Supplier,
    Vehicle,
    Warehouse,
)
from app.services.routing import (
    ROAD_SEGMENTS,
    get_road_segment_by_id,
    interpolate_position_along_polyline,
    polyline_distance_km,
)
from app.websocket_manager import ws_manager


class SimulationController:
    """Manages controllable GPS movement ticks and demo simulation lifecycle."""

    def __init__(self) -> None:
        self.running: bool = False
        self.paused: bool = False
        self.tick_count: int = 0
        self.speed_multiplier: float = 1.0
        self._task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()

    def status_dict(self) -> Dict[str, Any]:
        return {
            "simulation_running": self.running,
            "simulation_paused": self.paused,
            "simulation_tick": self.tick_count,
            "speed_multiplier": self.speed_multiplier,
        }

    def start_loop(self, interval_seconds: float = 1.5) -> None:
        if self._task is None or self._task.done():
            self.running = True
            self.paused = False
            self._task = asyncio.create_task(self._tick_loop(interval_seconds))
        else:
            self.running = True
            self.paused = False

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        self.paused = False
        if self.running and (self._task is None or self._task.done()):
            self.start_loop()

    def stop(self) -> None:
        self.running = False
        self.paused = False
        if self._task and not self._task.done():
            self._task.cancel()
        self._task = None

    async def _tick_loop(self, interval_seconds: float) -> None:
        try:
            while self.running:
                await asyncio.sleep(interval_seconds)
                if not self.paused:
                    db = SessionLocal()
                    try:
                        await self.step_once(db)
                    finally:
                        db.close()
        except asyncio.CancelledError:
            return

    async def step_once(self, db: Session) -> Dict[str, Any]:
        async with self._lock:
            self.tick_count += 1
            active_deliveries = (
                db.query(Delivery)
                .filter(Delivery.status.in_(["IN_TRANSIT", "REROUTED"]))
                .all()
            )

            moved_vehicles: List[Dict[str, Any]] = []
            completed_orders: List[Dict[str, Any]] = []

            for delivery in active_deliveries:
                route = (
                    db.query(Route)
                    .filter(Route.delivery_id == delivery.id, Route.is_active.is_(True))
                    .order_by(Route.version.desc())
                    .first()
                )
                vehicle = db.query(Vehicle).filter(Vehicle.id == delivery.vehicle_id).first()
                if not route or not vehicle:
                    continue

                # Step increment proportional to route distance & speed
                step_pct = max(6.0, min(14.0, (12.0 / max(4.0, route.distance_km)) * 8.0)) * self.speed_multiplier
                new_pct = min(100.0, round(delivery.progress_pct + step_pct, 1))
                delivery.progress_pct = new_pct
                delivery.simulation_tick_count += 1

                lat, lng = interpolate_position_along_polyline(route.waypoints_json, new_pct)
                vehicle.current_lat = lat
                vehicle.current_lng = lng
                vehicle.status = "EN_ROUTE"

                remaining_ratio = max(0.0, (100.0 - new_pct) / 100.0)
                delivery.eta_minutes = round(route.estimated_duration_min * remaining_ratio, 1)

                moved_vehicles.append(
                    {
                        "vehicle_id": vehicle.id,
                        "vehicle_code": vehicle.vehicle_code,
                        "delivery_id": delivery.id,
                        "order_code": delivery.order_code,
                        "lat": lat,
                        "lng": lng,
                        "progress_pct": new_pct,
                        "eta_minutes": delivery.eta_minutes,
                        "gps_source": vehicle.gps_source,
                    }
                )

                if new_pct >= 100.0:
                    delivery.status = "COMPLETED"
                    delivery.completed_at = datetime.now(timezone.utc)
                    delivery.eta_minutes = 0.0

                    # Finalize inventory consumption & delivery items
                    for item in delivery.items:
                        item.quantity_delivered = item.quantity_reserved
                        item.status = "DELIVERED"
                        inv = db.query(Inventory).filter(Inventory.id == item.inventory_id).first()
                        if inv:
                            deduct = min(inv.reserved_quantity, item.quantity_reserved)
                            inv.reserved_quantity -= deduct
                            inv.total_quantity = max(0, inv.total_quantity - deduct)
                            inv.available_quantity = max(0, inv.total_quantity - inv.reserved_quantity)

                    req = db.query(EmergencyRequest).filter(EmergencyRequest.id == delivery.request_id).first()
                    if req:
                        req.status = "DELIVERED"

                    vehicle.status = "AVAILABLE"
                    vehicle.current_delivery_id = None

                    db.add(
                        OperationalEvent(
                            event_type="DELIVERY_COMPLETED",
                            severity="SUCCESS",
                            title=f"Relief Order {delivery.order_code} Delivered",
                            description=(
                                f"{vehicle.vehicle_code} completed delivery to {delivery.destination_name}. "
                                f"Inventory finalized and vehicle returned to AVAILABLE pool."
                            ),
                            entity_type="delivery",
                            entity_id=delivery.order_code,
                            data_source="SIMULATED",
                        )
                    )
                    completed_orders.append(
                        {
                            "delivery_id": delivery.id,
                            "order_code": delivery.order_code,
                            "destination_name": delivery.destination_name,
                            "vehicle_code": vehicle.vehicle_code,
                        }
                    )

            db.commit()

            if moved_vehicles:
                await ws_manager.broadcast(
                    "vehicle_positions",
                    {
                        "tick": self.tick_count,
                        "vehicles": moved_vehicles,
                    },
                )

            if completed_orders:
                await ws_manager.broadcast(
                    "delivery_completed",
                    {
                        "tick": self.tick_count,
                        "completed": completed_orders,
                    },
                )

            return {
                "tick": self.tick_count,
                "moved": len(moved_vehicles),
                "completed": len(completed_orders),
            }


sim_controller = SimulationController()


def seed_baseline_infrastructure(db: Session) -> None:
    """Seeds regional suppliers, warehouses, inventory, and fleet if database is empty."""
    if db.query(Warehouse).count() > 0:
        return

    suppliers = [
        Supplier(
            code="SUP-01",
            name="Telangana Civil Supplies Corp",
            contact_name="Raghavendra Rao K.",
            phone="+91-40-2332-1100",
            location_name="Balanagar Industrial Estate, Hyderabad",
            latitude=17.4860,
            longitude=78.4400,
            supply_categories=["drinking_water", "food_packets", "blankets"],
            reliability_score=0.97,
            status="ACTIVE",
        ),
        Supplier(
            code="SUP-02",
            name="Hyderabad MedRelief Pharma Hub",
            contact_name="Dr. Swapna Reddy",
            phone="+91-40-2716-4490",
            location_name="Patancheru Logistics Park, Hyderabad",
            latitude=17.5345,
            longitude=78.2615,
            supply_categories=["medicines", "first_aid_kits", "drinking_water"],
            reliability_score=0.95,
            status="ACTIVE",
        ),
        Supplier(
            code="SUP-03",
            name="Deccan Disaster Logistics Hub",
            contact_name="Karthikeya V.",
            phone="+91-40-2250-8832",
            location_name="Uppal Industrial Corridor, Hyderabad",
            latitude=17.4080,
            longitude=78.5620,
            supply_categories=["emergency_equipment", "food_packets", "blankets", "first_aid_kits"],
            reliability_score=0.94,
            status="ACTIVE",
        ),
    ]
    db.add_all(suppliers)
    db.flush()

    warehouses = [
        Warehouse(
            code="W-01",
            supplier_id=suppliers[0].id,
            name="Balanagar Central Relief Depot",
            location_name="Balanagar, North Hyderabad",
            latitude=17.4840,
            longitude=78.4420,
            status="OPERATIONAL",
        ),
        Warehouse(
            code="W-02",
            supplier_id=suppliers[1].id,
            name="Patancheru Regional Reserve",
            location_name="Patancheru NH-65, West Hyderabad",
            latitude=17.5326,
            longitude=78.2640,
            status="OPERATIONAL",
        ),
        Warehouse(
            code="W-03",
            supplier_id=suppliers[2].id,
            name="Uppal Forward Staging Hub",
            location_name="Uppal Ring Road, East Hyderabad",
            latitude=17.4058,
            longitude=78.5591,
            status="OPERATIONAL",
        ),
    ]
    db.add_all(warehouses)
    db.flush()

    inventory_seed = [
        # W-01 Ambattur
        (warehouses[0].id, "drinking_water", "Potable Water Jerrycans (20L)", "cases", 2400, 300),
        (warehouses[0].id, "food_packets", "Ready-to-Eat Ration Packs", "packs", 3200, 400),
        (warehouses[0].id, "blankets", "Thermal Relief Blankets", "units", 1500, 200),
        (warehouses[0].id, "emergency_equipment", "Solar Lanterns & Rope Kits", "kits", 450, 80),
        # W-02 Sriperumbudur
        (warehouses[1].id, "medicines", "Essential Flood Med Packs", "kits", 1400, 200),
        (warehouses[1].id, "first_aid_kits", "Trauma & First-Aid Kits", "kits", 1200, 180),
        (warehouses[1].id, "drinking_water", "Potable Water Cases (12x1L)", "cases", 2600, 350),
        (warehouses[1].id, "food_packets", "High-Energy Meal Kits", "packs", 2000, 300),
        # W-03 Guindy
        (warehouses[2].id, "drinking_water", "Purified Water Packs", "cases", 1800, 250),
        (warehouses[2].id, "first_aid_kits", "Field Medical Kits", "kits", 900, 150),
        (warehouses[2].id, "emergency_equipment", "Inflatable Boats & Pumps", "sets", 320, 60),
        (warehouses[2].id, "medicines", "Antibiotic & ORS Packs", "kits", 850, 150),
        (warehouses[2].id, "blankets", "Waterproof Shelter Blankets", "units", 1100, 180),
    ]
    for wh_id, cat, name, unit, qty, thresh in inventory_seed:
        db.add(
            Inventory(
                warehouse_id=wh_id,
                supply_category=cat,
                item_name=name,
                unit=unit,
                total_quantity=qty,
                reserved_quantity=0,
                available_quantity=qty,
                min_threshold=thresh,
            )
        )

    vehicles_seed = [
        ("V-01", "Heavy Relief Truck Alpha", "truck", 1200, warehouses[0].latitude, warehouses[0].longitude, warehouses[0].id, 42.0),
        ("V-02", "Heavy Relief Truck Bravo", "truck", 1000, warehouses[1].latitude, warehouses[1].longitude, warehouses[1].id, 44.0),
        ("V-03", "Mini Truck Charlie", "mini_truck", 650, warehouses[2].latitude, warehouses[2].longitude, warehouses[2].id, 48.0),
        ("V-04", "Rapid Response Van Delta", "van", 450, warehouses[2].latitude, warehouses[2].longitude, warehouses[2].id, 54.0),
        ("V-05", "Emergency Medical Responder Echo", "emergency_vehicle", 400, warehouses[1].latitude, warehouses[1].longitude, warehouses[1].id, 58.0),
        ("V-06", "High-Clearance Flood Truck Foxtrot", "truck", 950, warehouses[0].latitude, warehouses[0].longitude, warehouses[0].id, 40.0),
    ]
    for code, name, cat, cap, lat, lng, wh_id, spd in vehicles_seed:
        db.add(
            Vehicle(
                vehicle_code=code,
                name=name,
                category=cat,
                capacity_units=cap,
                current_lat=lat,
                current_lng=lng,
                home_warehouse_id=wh_id,
                status="AVAILABLE",
                gps_source="simulated_gps",
                speed_kmh=spd,
            )
        )

    db.add(
        OperationalEvent(
            event_type="SYSTEM_READY",
            severity="INFO",
            title="RELIEFGRID Command Infrastructure Initialised",
            description="3 regional suppliers, 3 warehouses, and 6 fleet vehicles online (simulated_gps).",
            data_source="OPERATIONAL_DB",
        )
    )
    db.commit()


def reset_all_operational_data(db: Session) -> None:
    """Resets operational state cleanly back to baseline infrastructure."""
    sim_controller.stop()
    sim_controller.tick_count = 0

    db.query(AgentMessage).delete()
    db.query(AgentExecution).delete()
    db.query(OperationalEvent).delete()
    db.query(Route).delete()
    db.query(DeliveryItem).delete()
    db.query(Delivery).delete()
    db.query(RoadDisruption).delete()
    db.query(EmergencyRequest).delete()
    db.query(AffectedZone).delete()
    db.query(Incident).delete()
    db.query(Vehicle).delete()
    db.query(Inventory).delete()
    db.query(Warehouse).delete()
    db.query(Supplier).delete()
    db.commit()

    seed_baseline_infrastructure(db)


async def start_flood_emergency_simulation(
    db: Session,
    auto_approve: bool = False,
) -> Dict[str, Any]:
    """
    Reproducible flagship flood emergency scenario:
    1. Resets to clean baseline (3 warehouses, 3 suppliers, 6 vehicles)
    2. Creates primary Flood Incident + 3 AffectedZones
    3. Creates 4 prioritized EmergencyRequests across critical categories
    4. Executes the 6-agent LangGraph INITIAL_RESPONSE workflow
    5. Optionally approves initial orders if requested, otherwise holds at human dispatch gate
    6. Starts the background simulation loop
    """
    sim_controller.stop()
    async with sim_controller._lock:
        reset_all_operational_data(db)

    incident = Incident(
        code="INC-2026-FL01",
        title="Monsoon Urban Flash Flood — Hyderabad Musi & Lake Basin",
        disaster_type="FLOOD",
        severity="CRITICAL",
        status="ACTIVE",
        location_name="Musi River — Tolichowki — LB Nagar Corridor, Hyderabad",
        latitude=17.3850,
        longitude=78.4867,
        hazard_notes=(
            "Severe urban waterlogging reported across Chaderghat-Musi basin, Tolichowki Nadeem Colony, "
            "LB Nagar Saroornagar overflow, and Begumpet low-lying sectors. Combined atmospheric and field sensor alert."
        ),
        is_simulated=True,
    )
    db.add(incident)
    db.flush()

    zones = [
        AffectedZone(
            incident_id=incident.id,
            code="ZONE-MUSI",
            name="Chaderghat-Malakpet Musi Flood Basin",
            zone_type="FLOOD_PLAIN",
            severity="CRITICAL",
            center_lat=17.3735,
            center_lng=78.4975,
            radius_km=2.0,
            polygon_geojson=[
                [17.390, 78.482],
                [17.390, 78.515],
                [17.358, 78.515],
                [17.358, 78.482],
            ],
            population_affected=15400,
            status="ACTIVE",
            is_simulated=True,
        ),
        AffectedZone(
            incident_id=incident.id,
            code="ZONE-TOLI",
            name="Tolichowki-Nadeem Colony Waterlogged Basin",
            zone_type="WATERLOGGED",
            severity="HIGH",
            center_lat=17.3985,
            center_lng=78.4140,
            radius_km=2.0,
            polygon_geojson=[
                [17.412, 78.398],
                [17.412, 78.430],
                [17.384, 78.430],
                [17.384, 78.398],
            ],
            population_affected=12100,
            status="ACTIVE",
            is_simulated=True,
        ),
        AffectedZone(
            incident_id=incident.id,
            code="ZONE-LBN",
            name="LB Nagar-Saroornagar Lake Overflow Sector",
            zone_type="ISOLATED",
            severity="HIGH",
            center_lat=17.3457,
            center_lng=78.5522,
            radius_km=1.9,
            polygon_geojson=[
                [17.360, 78.536],
                [17.360, 78.568],
                [17.330, 78.568],
                [17.330, 78.536],
            ],
            population_affected=9800,
            status="ACTIVE",
            is_simulated=True,
        ),
    ]
    db.add_all(zones)
    db.flush()

    requests_seed = [
        EmergencyRequest(
            request_code="REQ-001",
            incident_id=incident.id,
            zone_id=zones[0].id,
            location_name="Chaderghat Musi Relief Camp",
            latitude=17.3735,
            longitude=78.4975,
            supply_category="drinking_water",
            quantity_requested=450,
            population_affected=4600,
            urgency="CRITICAL",
            status="PENDING",
            is_simulated=True,
        ),
        EmergencyRequest(
            request_code="REQ-002",
            incident_id=incident.id,
            zone_id=zones[1].id,
            location_name="Tolichowki Govt High School Shelter",
            latitude=17.3985,
            longitude=78.4140,
            supply_category="medicines",
            quantity_requested=320,
            population_affected=3800,
            urgency="CRITICAL",
            status="PENDING",
            is_simulated=True,
        ),
        EmergencyRequest(
            request_code="REQ-003",
            incident_id=incident.id,
            zone_id=zones[2].id,
            location_name="LB Nagar Indoor Stadium Camp",
            latitude=17.3457,
            longitude=78.5522,
            supply_category="food_packets",
            quantity_requested=600,
            population_affected=5100,
            urgency="HIGH",
            status="PENDING",
            is_simulated=True,
        ),
        EmergencyRequest(
            request_code="REQ-004",
            incident_id=incident.id,
            zone_id=zones[0].id,
            location_name="Begumpet-Rasoolpura Lowland Camp",
            latitude=17.4435,
            longitude=78.4670,
            supply_category="emergency_equipment",
            quantity_requested=140,
            population_affected=2900,
            urgency="HIGH",
            status="PENDING",
            is_simulated=True,
        ),
    ]
    db.add_all(requests_seed)
    db.add(
        OperationalEvent(
            event_type="DISASTER_ALERT",
            severity="CRITICAL",
            title=f"Flood Emergency Simulation Started ({incident.code})",
            description=(
                "3 affected flood zones and 4 emergency supply requests injected. "
                "Triggering 6-agent LangGraph coordination swarm."
            ),
            entity_type="incident",
            entity_id=incident.code,
            data_source="SIMULATED",
        )
    )
    db.commit()

    # Run the real 6-agent LangGraph workflow
    workflow_result = await run_swarm_workflow(
        db=db,
        workflow_type="INITIAL_RESPONSE",
        incident_id=incident.id,
        prefer_osrm=True,
        simulated_weather=False,
    )

    if auto_approve:
        pending_deliveries = db.query(Delivery).filter(Delivery.approval_status == "PENDING").all()
        for d in pending_deliveries:
            approve_delivery_dispatch(db, d.id, approved_by="Simulation Commander")
        db.commit()

    sim_controller.start_loop()

    await ws_manager.broadcast(
        "simulation_started",
        {
            "incident_code": incident.code,
            "run_id": workflow_result["run_id"],
            "created_deliveries": workflow_result["created_deliveries"],
        },
    )

    return {
        "incident_id": incident.id,
        "incident_code": incident.code,
        **workflow_result,
    }


def approve_delivery_dispatch(
    db: Session,
    delivery_id: int,
    approved_by: str = "Duty Operations Commander",
    decision: str = "APPROVE",
    notes: Optional[str] = None,
) -> Delivery:
    delivery = db.query(Delivery).filter(Delivery.id == delivery_id).first()
    if not delivery:
        raise ValueError(f"Delivery {delivery_id} not found")

    if decision == "APPROVE":
        delivery.approval_status = "APPROVED"
        delivery.approved_by = approved_by
        delivery.approved_at = datetime.now(timezone.utc)
        delivery.status = "IN_TRANSIT"
        if notes:
            delivery.notes = notes

        for item in delivery.items:
            item.status = "IN_TRANSIT"

        req = db.query(EmergencyRequest).filter(EmergencyRequest.id == delivery.request_id).first()
        if req:
            req.status = "IN_TRANSIT"

        if delivery.vehicle_id:
            veh = db.query(Vehicle).filter(Vehicle.id == delivery.vehicle_id).first()
            if veh:
                veh.status = "EN_ROUTE"
                veh.current_delivery_id = delivery.id

        db.add(
            OperationalEvent(
                event_type="DISPATCH_APPROVED",
                severity="SUCCESS",
                title=f"Dispatch Approved: {delivery.order_code}",
                description=(
                    f"Authorised by {approved_by}. Vehicle dispatched to {delivery.destination_name} "
                    f"(ETA {delivery.eta_minutes} min)."
                ),
                entity_type="delivery",
                entity_id=delivery.order_code,
                data_source="OPERATIONAL_DB",
            )
        )
    else:
        delivery.approval_status = "REJECTED"
        delivery.approved_by = approved_by
        delivery.approved_at = datetime.now(timezone.utc)
        delivery.status = "CANCELLED"
        if notes:
            delivery.notes = notes

        # Release reserved inventory & vehicle cleanly
        for item in delivery.items:
            item.status = "RELEASED"
            inv = db.query(Inventory).filter(Inventory.id == item.inventory_id).first()
            if inv:
                inv.reserved_quantity = max(0, inv.reserved_quantity - item.quantity_reserved)
                inv.available_quantity = inv.total_quantity - inv.reserved_quantity

        if delivery.vehicle_id:
            veh = db.query(Vehicle).filter(Vehicle.id == delivery.vehicle_id).first()
            if veh:
                veh.status = "AVAILABLE"
                veh.current_delivery_id = None

        req = db.query(EmergencyRequest).filter(EmergencyRequest.id == delivery.request_id).first()
        if req:
            req.status = "PENDING"
            req.quantity_allocated = max(0, req.quantity_allocated - sum(i.quantity_reserved for i in delivery.items))

        db.add(
            OperationalEvent(
                event_type="DISPATCH_REJECTED",
                severity="WARNING",
                title=f"Dispatch Rejected: {delivery.order_code}",
                description=f"Rejected by {approved_by}. Inventory reservations and vehicle released.",
                entity_type="delivery",
                entity_id=delivery.order_code,
                data_source="OPERATIONAL_DB",
            )
        )

    db.flush()
    return delivery


def select_impactful_road_segment(db: Session) -> Dict[str, Any]:
    """
    Picks an unblocked road segment currently traversed by an active delivery
    so that 'SIMULATE ROAD DISRUPTION' reliably triggers genuine route replanning.
    """
    active_disruptions = {
        d.road_segment_id for d in db.query(RoadDisruption).filter(RoadDisruption.is_active.is_(True)).all()
    }
    active_deliveries = (
        db.query(Delivery)
        .filter(Delivery.status.in_(["IN_TRANSIT", "REROUTED", "APPROVED", "PENDING_APPROVAL"]))
        .order_by(Delivery.id.asc())
        .all()
    )

    for delivery in active_deliveries:
        route = (
            db.query(Route)
            .filter(Route.delivery_id == delivery.id, Route.is_active.is_(True))
            .order_by(Route.version.desc())
            .first()
        )
        if not route or not route.road_segment_ids_json:
            continue
        # Prefer a middle segment on the active route that isn't already disrupted
        candidates = [s for s in route.road_segment_ids_json if s not in active_disruptions]
        if candidates:
            chosen_id = candidates[len(candidates) // 2]
            seg = get_road_segment_by_id(chosen_id)
            if seg:
                return seg

    # Fallback to high-flood-risk arterial segments not yet disrupted
    for preferred_id in ["SEG-KOT-CHA", "SEG-TOL-MEH", "SEG-UPP-CHA", "SEG-CHA-DIL"]:
        if preferred_id not in active_disruptions:
            seg = get_road_segment_by_id(preferred_id)
            if seg:
                return seg

    for seg in ROAD_SEGMENTS:
        if seg["segment_id"] not in active_disruptions:
            return seg

    return ROAD_SEGMENTS[0]


async def trigger_road_disruption_and_replan(
    db: Session,
    road_segment_id: Optional[str] = None,
    road_name: Optional[str] = None,
    disruption_type: str = "FLOOD_SUBMERGED",
    severity: str = "CRITICAL",
    description: Optional[str] = None,
    trigger_replan: bool = True,
) -> Dict[str, Any]:
    """Creates a RoadDisruption and triggers the 6-agent DYNAMIC_REPLANNING LangGraph workflow."""
    seg = get_road_segment_by_id(road_segment_id) if road_segment_id else select_impactful_road_segment(db)
    if not seg:
        seg = select_impactful_road_segment(db)

    geom = seg["geometry"]
    mid = geom[len(geom) // 2]
    count = db.query(RoadDisruption).count()
    code = f"DIS-{count + 1:03d}"

    disruption = RoadDisruption(
        code=code,
        road_segment_id=seg["segment_id"],
        road_name=road_name or seg["road_name"],
        disruption_type=disruption_type,
        severity=severity,
        latitude=mid[0],
        longitude=mid[1],
        radius_km=0.55,
        description=description
        or f"Sudden floodwater surge & embankment breach reported on {seg['road_name']} ({seg['segment_id']}). Corridor impassable.",
        is_active=True,
        is_simulated=True,
    )
    db.add(disruption)
    db.flush()

    db.add(
        OperationalEvent(
            event_type="ROAD_DISRUPTION",
            severity="CRITICAL",
            title=f"Road Closure Reported: {disruption.road_name}",
            description=disruption.description,
            entity_type="road_disruption",
            entity_id=disruption.code,
            data_source="SIMULATED",
        )
    )
    db.commit()

    await ws_manager.broadcast(
        "road_disruption_added",
        {
            "id": disruption.id,
            "code": disruption.code,
            "road_segment_id": disruption.road_segment_id,
            "road_name": disruption.road_name,
            "latitude": disruption.latitude,
            "longitude": disruption.longitude,
        },
    )

    replan_result: Optional[Dict[str, Any]] = None
    if trigger_replan:
        incident = db.query(Incident).filter(Incident.status == "ACTIVE").order_by(Incident.id.desc()).first()
        replan_result = await run_swarm_workflow(
            db=db,
            workflow_type="DYNAMIC_REPLANNING",
            incident_id=incident.id if incident else None,
            disruption_id=disruption.id,
            prefer_osrm=False,
            simulated_weather=False,
        )

    return {
        "disruption": {
            "id": disruption.id,
            "code": disruption.code,
            "road_segment_id": disruption.road_segment_id,
            "road_name": disruption.road_name,
            "latitude": disruption.latitude,
            "longitude": disruption.longitude,
            "severity": disruption.severity,
        },
        "replan_workflow": replan_result,
    }
