import pytest
from unittest.mock import patch

from app.models import Delivery, Route
from app.services.routing import calculate_risk_aware_route
from app.services.simulation import (
    approve_delivery_dispatch,
    start_flood_emergency_simulation,
    trigger_road_disruption_and_replan,
)


@pytest.mark.asyncio
async def test_networkx_routing_fallback_and_disruption_avoidance():
    with patch("app.services.routing._try_osrm_route", return_value=None):
        route1 = await calculate_risk_aware_route(
            origin_lat=17.3833,
            origin_lng=78.4845,  # Koti
            dest_lat=17.3735,
            dest_lng=78.4975,  # Chaderghat
            active_disruptions=[],
            affected_zones=[],
            prefer_osrm=True,
        )
    assert route1["routing_provider"] == "networkx_hazard_avoidance"
    assert len(route1["waypoints"]) > 2  # Never a straight line
    assert "SEG-KOT-CHA" in route1["road_segment_ids"]

    # Now disrupt SEG-KOT-CHA and verify route avoids it via alternate detour
    route2 = await calculate_risk_aware_route(
        origin_lat=17.3833,
        origin_lng=78.4845,
        dest_lat=17.3735,
        dest_lng=78.4975,
        active_disruptions=[
            {
                "road_segment_id": "SEG-KOT-CHA",
                "road_name": "Koti-Chaderghat Musi Crossing",
                "latitude": 17.3785,
                "longitude": 78.4910,
                "radius_km": 0.55,
            }
        ],
        affected_zones=[],
        prefer_osrm=False,
    )
    assert "SEG-KOT-CHA" not in route2["road_segment_ids"]
    assert route2["distance_km"] >= route1["distance_km"]


@pytest.mark.asyncio
async def test_dynamic_disruption_reroutes_active_delivery(db_session):
    sim_res = await start_flood_emergency_simulation(db_session, auto_approve=False)
    assert len(sim_res["created_deliveries"]) == 4

    # Approve all orders so vehicles are IN_TRANSIT
    deliveries = db_session.query(Delivery).all()
    for d in deliveries:
        approve_delivery_dispatch(db_session, d.id, approved_by="Commander", decision="APPROVE")
    db_session.commit()

    # Pick a segment on an active route and trigger road disruption
    first_delivery = deliveries[0]
    initial_route = (
        db_session.query(Route)
        .filter(Route.delivery_id == first_delivery.id, Route.is_active.is_(True))
        .first()
    )
    target_seg = initial_route.road_segment_ids_json[0]

    disruption_res = await trigger_road_disruption_and_replan(
        db=db_session,
        road_segment_id=target_seg,
        trigger_replan=True,
    )
    replan = disruption_res["replan_workflow"]
    assert replan is not None
    assert len(replan["rerouted_deliveries"]) >= 1

    db_session.refresh(first_delivery)
    new_route = (
        db_session.query(Route)
        .filter(Route.delivery_id == first_delivery.id, Route.is_active.is_(True))
        .first()
    )
    assert new_route.version == 2
    assert target_seg not in new_route.road_segment_ids_json
    assert first_delivery.status == "REROUTED"
