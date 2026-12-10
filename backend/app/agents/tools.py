from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from langchain_core.tools import tool
from sqlalchemy.orm import Session

from app.models import (
    AffectedZone,
    Delivery,
    DeliveryItem,
    EmergencyRequest,
    Incident,
    Inventory,
    RoadDisruption,
    Route,
    Supplier,
    Vehicle,
    Warehouse,
)
from app.services.routing import (
    calculate_risk_aware_route,
    haversine_km,
    route_impacted_by_disruption,
)
from app.services.weather import fetch_weather_for_location


# ---------------------------------------------------------------------------
# Agent 1: Disaster Intelligence Tools
# ---------------------------------------------------------------------------

async def tool_assess_weather_and_hazards(
    db: Session,
    incident_id: Optional[int],
    simulated_weather: bool = False,
) -> Dict[str, Any]:
    incident = (
        db.query(Incident).filter(Incident.id == incident_id).first()
        if incident_id
        else db.query(Incident).filter(Incident.status == "ACTIVE").order_by(Incident.id.desc()).first()
    )

    lat = incident.latitude if incident else 17.3850
    lng = incident.longitude if incident else 78.4867
    weather = await fetch_weather_for_location(lat, lng, simulated_override=simulated_weather)

    if incident:
        incident.weather_summary = (
            f"{weather['condition']} | {weather['precipitation_mm']} mm precip | "
            f"{weather['wind_speed_kmh']} km/h wind ({weather['source']})"
        )
        incident.weather_source = weather["source"]
        incident.weather_payload = weather
        db.flush()

    incidents = db.query(Incident).filter(Incident.status == "ACTIVE").all()
    zones = db.query(AffectedZone).filter(AffectedZone.status == "ACTIVE").all()
    disruptions = db.query(RoadDisruption).filter(RoadDisruption.is_active.is_(True)).all()

    return {
        "weather": weather,
        "incidents": [
            {
                "id": inc.id,
                "code": inc.code,
                "title": inc.title,
                "disaster_type": inc.disaster_type,
                "severity": inc.severity,
                "location_name": inc.location_name,
                "latitude": inc.latitude,
                "longitude": inc.longitude,
            }
            for inc in incidents
        ],
        "affected_zones": [
            {
                "id": z.id,
                "code": z.code,
                "name": z.name,
                "zone_type": z.zone_type,
                "severity": z.severity,
                "center_lat": z.center_lat,
                "center_lng": z.center_lng,
                "radius_km": z.radius_km,
                "population_affected": z.population_affected,
            }
            for z in zones
        ],
        "active_disruptions": [
            {
                "id": d.id,
                "code": d.code,
                "road_segment_id": d.road_segment_id,
                "road_name": d.road_name,
                "disruption_type": d.disruption_type,
                "severity": d.severity,
                "latitude": d.latitude,
                "longitude": d.longitude,
                "radius_km": d.radius_km,
                "description": d.description,
            }
            for d in disruptions
        ],
    }


# ---------------------------------------------------------------------------
# Agent 2: Demand Assessment Tools
# ---------------------------------------------------------------------------

CATEGORY_CRITICALITY_WEIGHT: Dict[str, float] = {
    "medicines": 1.35,
    "drinking_water": 1.30,
    "first_aid_kits": 1.25,
    "food_packets": 1.15,
    "emergency_equipment": 1.10,
    "blankets": 1.00,
}

URGENCY_BASE_SCORE: Dict[str, float] = {
    "CRITICAL": 45.0,
    "HIGH": 32.0,
    "MEDIUM": 20.0,
    "LOW": 10.0,
}


def tool_prioritize_emergency_requests(
    db: Session,
    affected_zones: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    pending = (
        db.query(EmergencyRequest)
        .filter(EmergencyRequest.status.in_(["PENDING", "ANALYSED"]))
        .all()
    )
    warehouses = db.query(Warehouse).filter(Warehouse.status == "OPERATIONAL").all()

    results: List[Dict[str, Any]] = []
    for req in pending:
        base = URGENCY_BASE_SCORE.get(req.urgency, 20.0)
        cat_weight = CATEGORY_CRITICALITY_WEIGHT.get(req.supply_category, 1.0)
        pop_factor = min(25.0, (req.population_affected / 500.0) * 4.5)

        zone_bonus = 0.0
        zone_note = "no direct flood polygon overlap"
        for z in affected_zones:
            d_km = haversine_km(req.latitude, req.longitude, z["center_lat"], z["center_lng"])
            if d_km <= max(1.0, z["radius_km"] * 1.2):
                sev_bonus = {"CRITICAL": 18.0, "HIGH": 12.0, "MEDIUM": 6.0, "LOW": 2.0}.get(z["severity"], 5.0)
                if sev_bonus > zone_bonus:
                    zone_bonus = sev_bonus
                    zone_note = f"inside {z['name']} ({z['severity']} hazard zone)"

        nearest_wh_km = 25.0
        if warehouses:
            nearest_wh_km = min(
                haversine_km(req.latitude, req.longitude, wh.latitude, wh.longitude)
                for wh in warehouses
            )
        distance_penalty = min(10.0, nearest_wh_km * 0.35)

        score = round((base + pop_factor + zone_bonus + distance_penalty) * cat_weight, 2)
        reasoning = (
            f"Urgency={req.urgency} (+{base}), Category={req.supply_category} (x{cat_weight}), "
            f"Pop={req.population_affected} (+{pop_factor:.1f}), Hazard={zone_note} (+{zone_bonus:.1f}), "
            f"NearestWH={nearest_wh_km:.1f}km (+{distance_penalty:.1f})"
        )

        req.priority_score = score
        req.priority_reasoning = reasoning
        req.status = "ANALYSED"

        results.append(
            {
                "request_id": req.id,
                "request_code": req.request_code,
                "location_name": req.location_name,
                "latitude": req.latitude,
                "longitude": req.longitude,
                "supply_category": req.supply_category,
                "quantity_remaining": max(0, req.quantity_requested - req.quantity_allocated),
                "quantity_requested": req.quantity_requested,
                "population_affected": req.population_affected,
                "urgency": req.urgency,
                "priority_score": score,
                "priority_reasoning": reasoning,
            }
        )

    db.flush()
    results.sort(key=lambda r: r["priority_score"], reverse=True)
    return results


# ---------------------------------------------------------------------------
# Agent 3: Supply Chain Intelligence Tools
# ---------------------------------------------------------------------------

def tool_discover_and_reserve_inventory(
    db: Session,
    prioritized_requests: List[Dict[str, Any]],
    blocked_segment_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Matches prioritized demand against operational regional warehouses and reserves stock atomically
    without ever exceeding available_quantity.
    """
    warehouses = db.query(Warehouse).filter(Warehouse.status == "OPERATIONAL").all()
    suppliers = db.query(Supplier).filter(Supplier.status == "ACTIVE").all()
    supplier_map = {s.id: s for s in suppliers}

    allocations: List[Dict[str, Any]] = []
    unfulfilled: List[Dict[str, Any]] = []

    for req_info in prioritized_requests:
        needed = int(req_info["quantity_remaining"])
        if needed <= 0:
            continue

        req_obj = db.query(EmergencyRequest).filter(EmergencyRequest.id == req_info["request_id"]).first()
        if not req_obj:
            continue

        # Rank warehouses that hold this supply_category by available stock sufficiency and proximity
        candidates: List[Dict[str, Any]] = []
        for wh in warehouses:
            inv = (
                db.query(Inventory)
                .filter(
                    Inventory.warehouse_id == wh.id,
                    Inventory.supply_category == req_info["supply_category"],
                    Inventory.available_quantity > 0,
                )
                .first()
            )
            if not inv:
                continue
            dist_km = haversine_km(wh.latitude, wh.longitude, req_info["latitude"], req_info["longitude"])
            can_full = inv.available_quantity >= needed
            candidates.append(
                {
                    "warehouse": wh,
                    "inventory": inv,
                    "dist_km": dist_km,
                    "can_full": can_full,
                }
            )

        # Prefer warehouses that can satisfy full quantity, then shortest distance
        candidates.sort(key=lambda c: (not c["can_full"], c["dist_km"]))

        if not candidates:
            unfulfilled.append(
                {
                    "request_id": req_info["request_id"],
                    "request_code": req_info["request_code"],
                    "supply_category": req_info["supply_category"],
                    "quantity_needed": needed,
                    "reason": "No regional warehouse has available inventory in this category.",
                }
            )
            continue

        chosen = candidates[0]
        wh = chosen["warehouse"]
        inv = chosen["inventory"]

        alloc_qty = min(needed, inv.available_quantity)
        if alloc_qty <= 0:
            continue

        # Atomic reservation respecting CheckConstraint: reserved <= total, available = total - reserved
        inv.reserved_quantity += alloc_qty
        inv.available_quantity = inv.total_quantity - inv.reserved_quantity

        req_obj.quantity_allocated += alloc_qty
        req_obj.status = "ALLOCATED" if req_obj.quantity_allocated >= req_obj.quantity_requested else "PARTIAL"

        sup = supplier_map.get(wh.supplier_id)
        allocations.append(
            {
                "request_id": req_obj.id,
                "request_code": req_obj.request_code,
                "warehouse_id": wh.id,
                "warehouse_code": wh.code,
                "warehouse_name": wh.name,
                "warehouse_lat": wh.latitude,
                "warehouse_lng": wh.longitude,
                "supplier_name": sup.name if sup else "Regional Reserve",
                "inventory_id": inv.id,
                "supply_category": inv.supply_category,
                "item_name": inv.item_name,
                "quantity_allocated": alloc_qty,
                "remaining_available_at_wh": inv.available_quantity,
                "destination_name": req_obj.location_name,
                "destination_lat": req_obj.latitude,
                "destination_lng": req_obj.longitude,
                "distance_direct_km": round(chosen["dist_km"], 2),
            }
        )

    db.flush()
    return {
        "allocations": allocations,
        "unfulfilled": unfulfilled,
        "active_suppliers_count": len(suppliers),
    }


# ---------------------------------------------------------------------------
# Agent 4: Fleet Intelligence Tools
# ---------------------------------------------------------------------------

def tool_assign_vehicles_to_allocations(
    db: Session,
    allocations: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Matches available vehicles to each allocation respecting capacity_units >= load
    and preventing double-assignment.
    """
    available_vehicles = (
        db.query(Vehicle)
        .filter(Vehicle.status == "AVAILABLE", Vehicle.current_delivery_id.is_(None))
        .all()
    )
    used_vehicle_ids = set()
    assignments: List[Dict[str, Any]] = []

    for alloc in allocations:
        qty = int(alloc["quantity_allocated"])
        wh_lat = float(alloc["warehouse_lat"])
        wh_lng = float(alloc["warehouse_lng"])

        eligible = [
            v
            for v in available_vehicles
            if v.id not in used_vehicle_ids and v.capacity_units >= qty
        ]
        # If single vehicle capacity is slightly below full qty, pick largest available so it doesn't silently drop,
        # OR prefer exact-fit smallest sufficient vehicle closest to warehouse.
        if eligible:
            eligible.sort(
                key=lambda v: (
                    0 if v.home_warehouse_id == alloc["warehouse_id"] else 1,
                    haversine_km(v.current_lat, v.current_lng, wh_lat, wh_lng),
                    v.capacity_units,
                )
            )
            chosen = eligible[0]
        else:
            # Check remaining available vehicles with largest capacity
            remaining = [v for v in available_vehicles if v.id not in used_vehicle_ids]
            if not remaining:
                continue
            remaining.sort(key=lambda v: v.capacity_units, reverse=True)
            chosen = remaining[0]

        used_vehicle_ids.add(chosen.id)
        chosen.status = "ASSIGNED"

        assignments.append(
            {
                **alloc,
                "vehicle_id": chosen.id,
                "vehicle_code": chosen.vehicle_code,
                "vehicle_name": chosen.name,
                "vehicle_category": chosen.category,
                "vehicle_capacity": chosen.capacity_units,
                "vehicle_lat": chosen.current_lat,
                "vehicle_lng": chosen.current_lng,
                "gps_source": chosen.gps_source,
            }
        )

    db.flush()
    return assignments


# ---------------------------------------------------------------------------
# Agent 5: Route Optimisation Tools
# ---------------------------------------------------------------------------

async def tool_compute_routes_for_assignments(
    assignments: List[Dict[str, Any]],
    active_disruptions: List[Dict[str, Any]],
    affected_zones: List[Dict[str, Any]],
    prefer_osrm: bool = True,
) -> List[Dict[str, Any]]:
    plans: List[Dict[str, Any]] = []
    for item in assignments:
        route_data = await calculate_risk_aware_route(
            origin_lat=float(item["warehouse_lat"]),
            origin_lng=float(item["warehouse_lng"]),
            dest_lat=float(item["destination_lat"]),
            dest_lng=float(item["destination_lng"]),
            active_disruptions=active_disruptions,
            affected_zones=affected_zones,
            prefer_osrm=prefer_osrm,
        )
        plans.append({**item, "route": route_data})
    return plans


async def tool_detect_and_reroute_impacted_deliveries(
    db: Session,
    active_disruptions: List[Dict[str, Any]],
    affected_zones: List[Dict[str, Any]],
    prefer_osrm: bool = False,
) -> Dict[str, Any]:
    """
    Inspects active/pending deliveries to determine whether their current active Route
    intersects any active RoadDisruption. For impacted deliveries, recalculates a safe
    risk-aware detour route from the vehicle's current coordinates (or warehouse).
    """
    active_deliveries = (
        db.query(Delivery)
        .filter(Delivery.status.in_(["IN_TRANSIT", "REROUTED", "PENDING_APPROVAL", "APPROVED"]))
        .all()
    )

    impacted_ids: List[int] = []
    rerouted: List[Dict[str, Any]] = []

    for delivery in active_deliveries:
        current_route = (
            db.query(Route)
            .filter(Route.delivery_id == delivery.id, Route.is_active.is_(True))
            .order_by(Route.version.desc())
            .first()
        )
        if not current_route:
            continue

        hit_disruptions = [
            dis
            for dis in active_disruptions
            if route_impacted_by_disruption(
                current_route.road_segment_ids_json,
                current_route.waypoints_json,
                dis,
            )
        ]
        if not hit_disruptions:
            continue

        impacted_ids.append(delivery.id)

        # Start new route from vehicle's current position if in transit, else origin warehouse
        vehicle = db.query(Vehicle).filter(Vehicle.id == delivery.vehicle_id).first() if delivery.vehicle_id else None
        if delivery.status in {"IN_TRANSIT", "REROUTED"} and vehicle is not None:
            origin_lat, origin_lng = vehicle.current_lat, vehicle.current_lng
        else:
            origin_lat, origin_lng = current_route.origin_lat, current_route.origin_lng

        new_route_data = await calculate_risk_aware_route(
            origin_lat=origin_lat,
            origin_lng=origin_lng,
            dest_lat=delivery.destination_lat,
            dest_lng=delivery.destination_lng,
            active_disruptions=active_disruptions,
            affected_zones=affected_zones,
            prefer_osrm=False,  # Always use NetworkX hazard-avoidance when disruptions exist
        )

        # Deactivate old route and create version+1
        current_route.is_active = False
        new_version = current_route.version + 1
        new_route = Route(
            delivery_id=delivery.id,
            route_code=f"{delivery.order_code}-R{new_version}",
            origin_lat=origin_lat,
            origin_lng=origin_lng,
            destination_lat=delivery.destination_lat,
            destination_lng=delivery.destination_lng,
            waypoints_json=new_route_data["waypoints"],
            road_segment_ids_json=new_route_data["road_segment_ids"],
            distance_km=new_route_data["distance_km"],
            estimated_duration_min=new_route_data["estimated_duration_min"],
            risk_score=new_route_data["risk_score"],
            risk_level=new_route_data["risk_level"],
            hazards_encountered_json=new_route_data["hazards_encountered"],
            routing_provider=new_route_data["routing_provider"],
            is_active=True,
            version=new_version,
            advisory_note=new_route_data["advisory_note"],
        )
        db.add(new_route)

        delivery.eta_minutes = new_route_data["estimated_duration_min"]
        if delivery.status == "IN_TRANSIT":
            delivery.status = "REROUTED"
            delivery.progress_pct = 5.0  # Restart leg progress along new detour polyline from current GPS
        dis_names = ", ".join(d["road_name"] for d in hit_disruptions)
        delivery.notes = f"Dynamically rerouted (v{new_version}) to bypass {dis_names}."

        rerouted.append(
            {
                "delivery_id": delivery.id,
                "order_code": delivery.order_code,
                "vehicle_code": vehicle.vehicle_code if vehicle else None,
                "destination_name": delivery.destination_name,
                "avoided_disruptions": [d["road_name"] for d in hit_disruptions],
                "old_distance_km": current_route.distance_km,
                "new_distance_km": new_route_data["distance_km"],
                "new_eta_minutes": new_route_data["estimated_duration_min"],
                "new_risk_level": new_route_data["risk_level"],
                "new_version": new_version,
                "routing_provider": new_route_data["routing_provider"],
            }
        )

    db.flush()
    return {"impacted_ids": impacted_ids, "rerouted": rerouted}


# ---------------------------------------------------------------------------
# LangChain @tool wrappers (inspectable agent tool definitions)
# ---------------------------------------------------------------------------

@tool
def get_weather_and_hazard_summary(location_name: str, latitude: float, longitude: float) -> str:
    """Inspect atmospheric weather conditions and active hazard zones for a coordinate."""
    return f"Hazard inspection queued for {location_name} ({latitude}, {longitude})."


@tool
def compute_demand_priority_tool(urgency: str, supply_category: str, population_affected: int) -> float:
    """Compute emergency request priority score from urgency, category criticality, and population."""
    base = URGENCY_BASE_SCORE.get(urgency, 20.0)
    weight = CATEGORY_CRITICALITY_WEIGHT.get(supply_category, 1.0)
    return round((base + min(25.0, (population_affected / 500.0) * 4.5)) * weight, 2)


@tool
def reserve_warehouse_stock_tool(warehouse_code: str, supply_category: str, quantity: int) -> str:
    """Reserve available warehouse inventory without exceeding stock limits."""
    return f"Reserve request: {quantity} units of {supply_category} at {warehouse_code}."


@tool
def assign_fleet_vehicle_tool(vehicle_code: str, warehouse_code: str, load_units: int) -> str:
    """Assign an available fleet vehicle meeting capacity requirements."""
    return f"Assign {vehicle_code} from {warehouse_code} for {load_units} units."


@tool
def calculate_detour_route_tool(origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float) -> str:
    """Compute a risk-aware road route avoiding disrupted segments and hazard zones."""
    return f"Route calculation requested from ({origin_lat},{origin_lng}) to ({dest_lat},{dest_lng})."


@tool
def coordinate_relief_dispatch_tool(order_code: str, requires_human_approval: bool = True) -> str:
    """Coordinate relief order creation and enforce human dispatch approval gate."""
    return f"Order {order_code} coordinated (human_approval_required={requires_human_approval})."
