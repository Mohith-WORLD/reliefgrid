import pytest
from unittest.mock import patch

from app.agents.runner import run_swarm_workflow
from app.models import AffectedZone, AgentExecution, AgentMessage, EmergencyRequest, Incident
from app.services.weather import fetch_weather_for_location


@pytest.mark.asyncio
async def test_weather_api_fallback_on_failure():
    with patch("app.services.weather.httpx.AsyncClient.get", side_effect=RuntimeError("Network unreachable")):
        weather = await fetch_weather_for_location(17.3850, 78.4867, simulated_override=False)
    assert weather["source"] == "simulated_fallback"
    assert weather["is_simulated"] is True
    assert weather["precipitation_mm"] > 0
    assert "ground incident" in weather["advisory"].lower() or "weather telemetry" in weather["advisory"].lower()


@pytest.mark.asyncio
async def test_six_agents_langgraph_collaboration(db_session):
    inc = Incident(
        code="INC-TEST-01",
        title="Test Hyderabad Musi Flood Basin",
        disaster_type="FLOOD",
        severity="CRITICAL",
        status="ACTIVE",
        location_name="Chaderghat",
        latitude=17.3735,
        longitude=78.4975,
        is_simulated=True,
    )
    db_session.add(inc)
    db_session.flush()

    zone = AffectedZone(
        incident_id=inc.id,
        code="Z-TEST-01",
        name="Chaderghat Flood Zone",
        zone_type="FLOOD_PLAIN",
        severity="CRITICAL",
        center_lat=17.3735,
        center_lng=78.4975,
        radius_km=1.8,
        population_affected=5000,
        status="ACTIVE",
    )
    db_session.add(zone)
    db_session.flush()

    req = EmergencyRequest(
        request_code="REQ-T01",
        incident_id=inc.id,
        zone_id=zone.id,
        location_name="Chaderghat Relief Point",
        latitude=17.3735,
        longitude=78.4975,
        supply_category="drinking_water",
        quantity_requested=300,
        population_affected=3000,
        urgency="CRITICAL",
        status="PENDING",
    )
    db_session.add(req)
    db_session.commit()

    res = await run_swarm_workflow(
        db=db_session,
        workflow_type="INITIAL_RESPONSE",
        incident_id=inc.id,
        prefer_osrm=False,
        simulated_weather=True,
    )

    assert len(res["created_deliveries"]) == 1
    executions = db_session.query(AgentExecution).filter(AgentExecution.run_id == res["run_id"]).all()
    agent_names = {e.agent_name for e in executions}
    assert agent_names == {
        "disaster_intelligence",
        "demand_assessment",
        "supply_chain",
        "fleet_intelligence",
        "route_optimisation",
        "emergency_orchestrator",
    }

    messages = db_session.query(AgentMessage).filter(AgentMessage.run_id == res["run_id"]).all()
    assert len(messages) >= 6
    assert any(m.sender_agent == "supply_chain" and m.recipient_agent == "fleet_intelligence" for m in messages)
