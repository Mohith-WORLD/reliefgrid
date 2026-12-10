import time
from datetime import datetime, timezone
from typing import Any, Dict

from langchain_core.runnables import RunnableConfig

from app.agents.state import OperationalState
from app.agents.tools import (
    calculate_detour_route_tool,
    tool_compute_routes_for_assignments,
    tool_detect_and_reroute_impacted_deliveries,
)
from app.services.llm import agenerate_agent_reasoning


AGENT_TOOLS = [calculate_detour_route_tool]


async def route_optimisation_node(state: OperationalState, config: RunnableConfig) -> Dict[str, Any]:
    """
    Agent 5: Computes risk-aware road routes for new assignments and detects/reroutes
    existing deliveries impacted by active road disruptions.
    """
    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    db = config["configurable"]["db"]

    disruptions = state.get("active_disruptions", [])
    zones = state.get("affected_zones", [])
    prefer_osrm = state.get("prefer_osrm", True) and len(disruptions) == 0

    new_plans = await tool_compute_routes_for_assignments(
        assignments=state.get("vehicle_assignments", []),
        active_disruptions=disruptions,
        affected_zones=zones,
        prefer_osrm=prefer_osrm,
    )

    reroute_result = {"impacted_ids": [], "rerouted": []}
    if state["workflow_type"] == "DYNAMIC_REPLANNING" or disruptions:
        reroute_result = await tool_detect_and_reroute_impacted_deliveries(
            db=db,
            active_disruptions=disruptions,
            affected_zones=zones,
            prefer_osrm=False,
        )

    rerouted = reroute_result["rerouted"]
    parts = []
    if new_plans:
        providers = sorted({p["route"]["routing_provider"] for p in new_plans})
        parts.append(f"Calculated {len(new_plans)} risk-aware route(s) via {', '.join(providers)}.")
    if rerouted:
        codes = [f"{r['order_code']} (v{r['new_version']}, {r['new_distance_km']}km)" for r in rerouted]
        parts.append(f"Rerouted {len(rerouted)} impacted delivery(s): {', '.join(codes)} bypassing active closures.")
    if not parts:
        parts.append("Verified all active delivery corridors remain clear of current road disruptions.")

    det_summary = " ".join(parts) + " Advisory: routes are risk-aware planning recommendations, not guaranteed safe."

    reasoning, mode = await agenerate_agent_reasoning(
        agent_name="Route Optimisation Agent",
        context_prompt=f"NewPlans={len(new_plans)}, Rerouted={len(rerouted)}, ActiveDisruptions={len(disruptions)}",
        deterministic_summary=det_summary,
    )

    duration_ms = int((time.perf_counter() - t0) * 1000)
    completed = datetime.now(timezone.utc)

    events = []
    if rerouted:
        events.append(
            {
                "event_type": "REPLANNING_EXECUTED",
                "severity": "WARNING",
                "title": f"Dynamic Route Replanning ({len(rerouted)} order(s) updated)",
                "description": det_summary,
                "entity_type": "route",
                "entity_id": rerouted[0]["order_code"],
                "data_source": "OPERATIONAL_DB",
            }
        )

    return {
        "route_plans": new_plans,
        "impacted_delivery_ids": reroute_result["impacted_ids"],
        "rerouted_deliveries": rerouted,
        "execution_records": [
            {
                "agent_name": "route_optimisation",
                "workflow_type": state["workflow_type"],
                "status": "SUCCESS",
                "execution_mode": mode,
                "current_task": "Risk-aware road graph routing & disruption detour calculation",
                "input_summary": f"Assignments={len(state.get('vehicle_assignments', []))}, Disruptions={len(disruptions)}",
                "output_summary": reasoning,
                "structured_output_json": {
                    "new_routes_count": len(new_plans),
                    "rerouted_count": len(rerouted),
                    "impacted_delivery_ids": reroute_result["impacted_ids"],
                    "tools": [t.name for t in AGENT_TOOLS],
                },
                "duration_ms": duration_ms,
                "started_at": started,
                "completed_at": completed,
            }
        ],
        "agent_messages": [
            {
                "sender_agent": "route_optimisation",
                "recipient_agent": "emergency_orchestrator",
                "message_type": "ROUTE_COMPUTED",
                "summary": det_summary,
                "payload_json": {
                    "new_routes": [
                        {
                            "request_code": p["request_code"],
                            "distance_km": p["route"]["distance_km"],
                            "eta_min": p["route"]["estimated_duration_min"],
                            "risk_level": p["route"]["risk_level"],
                            "provider": p["route"]["routing_provider"],
                        }
                        for p in new_plans
                    ],
                    "rerouted": rerouted,
                },
            }
        ],
        "operational_events": events,
    }
