import time
from datetime import datetime, timezone
from typing import Any, Dict

from langchain_core.runnables import RunnableConfig

from app.agents.state import OperationalState
from app.agents.tools import get_weather_and_hazard_summary, tool_assess_weather_and_hazards
from app.services.llm import agenerate_agent_reasoning


AGENT_TOOLS = [get_weather_and_hazard_summary]


async def disaster_intelligence_node(state: OperationalState, config: RunnableConfig) -> Dict[str, Any]:
    """Agent 1: Monitors weather API + hazard zones + road disruptions."""
    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    db = config["configurable"]["db"]

    intel = await tool_assess_weather_and_hazards(
        db=db,
        incident_id=state.get("incident_id"),
        simulated_weather=state.get("simulated_weather", False),
    )

    weather = intel["weather"]
    zones = intel["affected_zones"]
    disruptions = intel["active_disruptions"]

    det_summary = (
        f"Evaluated {len(intel['incidents'])} active incident(s), {len(zones)} affected zone(s), "
        f"and {len(disruptions)} road disruption(s). Weather ({weather['source']}): "
        f"{weather['condition']}, {weather['precipitation_mm']}mm precip, {weather['wind_speed_kmh']}km/h wind "
        f"(atmospheric risk={weather['atmospheric_risk']}; combined with ground hazard reports)."
    )
    reasoning, mode = await agenerate_agent_reasoning(
        agent_name="Disaster Intelligence Agent",
        context_prompt=f"Workflow={state['workflow_type']}, Weather={weather}, Zones={len(zones)}, Disruptions={len(disruptions)}",
        deterministic_summary=det_summary,
    )

    duration_ms = int((time.perf_counter() - t0) * 1000)
    completed = datetime.now(timezone.utc)

    next_recipient = (
        "route_optimisation" if state["workflow_type"] == "DYNAMIC_REPLANNING" else "demand_assessment"
    )

    return {
        "weather_report": weather,
        "active_incidents": intel["incidents"],
        "affected_zones": zones,
        "active_disruptions": disruptions,
        "execution_records": [
            {
                "agent_name": "disaster_intelligence",
                "workflow_type": state["workflow_type"],
                "status": "SUCCESS",
                "execution_mode": mode,
                "current_task": "Weather telemetry fusion & geospatial hazard assessment",
                "input_summary": f"Incident ID={state.get('incident_id')}, simulated_weather={state.get('simulated_weather')}",
                "output_summary": reasoning,
                "structured_output_json": {
                    "weather_source": weather["source"],
                    "atmospheric_risk": weather["atmospheric_risk"],
                    "zones_count": len(zones),
                    "disruptions_count": len(disruptions),
                    "tools": [t.name for t in AGENT_TOOLS],
                },
                "duration_ms": duration_ms,
                "started_at": started,
                "completed_at": completed,
            }
        ],
        "agent_messages": [
            {
                "sender_agent": "disaster_intelligence",
                "recipient_agent": next_recipient,
                "message_type": "INTELLIGENCE_UPDATE",
                "summary": f"Hazard intelligence updated: {len(zones)} zones, {len(disruptions)} active road closures; weather risk {weather['atmospheric_risk']}.",
                "payload_json": {
                    "weather_source": weather["source"],
                    "atmospheric_risk": weather["atmospheric_risk"],
                    "zone_codes": [z["code"] for z in zones],
                    "disruption_segments": [d["road_segment_id"] for d in disruptions],
                },
            }
        ],
        "operational_events": [
            {
                "event_type": "WEATHER_UPDATE",
                "severity": "WARNING" if weather["atmospheric_risk"] in {"HIGH", "CRITICAL"} else "INFO",
                "title": f"Weather & Hazard Telemetry ({weather['source']})",
                "description": reasoning,
                "entity_type": "incident",
                "entity_id": str(state.get("incident_id") or ""),
                "data_source": "SIMULATED" if weather["is_simulated"] else "LIVE_API",
            }
        ],
    }
