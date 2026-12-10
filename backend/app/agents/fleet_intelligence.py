import time
from datetime import datetime, timezone
from typing import Any, Dict

from langchain_core.runnables import RunnableConfig

from app.agents.state import OperationalState
from app.agents.tools import assign_fleet_vehicle_tool, tool_assign_vehicles_to_allocations
from app.services.llm import agenerate_agent_reasoning


AGENT_TOOLS = [assign_fleet_vehicle_tool]


async def fleet_intelligence_node(state: OperationalState, config: RunnableConfig) -> Dict[str, Any]:
    """Agent 4: Matches available vehicles with capacity and assigns them to allocations."""
    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    db = config["configurable"]["db"]

    assignments = tool_assign_vehicles_to_allocations(
        db=db,
        allocations=state.get("inventory_allocations", []),
    )

    if assignments:
        pairs = [f"{a['vehicle_code']}->{a['request_code']}" for a in assignments]
        det_summary = (
            f"Assigned {len(assignments)} vehicle(s) ({', '.join(pairs)}) matching capacity & proximity. "
            f"Telemetry source: simulated_gps."
        )
    elif state["workflow_type"] == "DYNAMIC_REPLANNING":
        from app.models import Vehicle
        standby = db.query(Vehicle).filter(Vehicle.status == "AVAILABLE").all()
        standby_codes = ", ".join(v.vehicle_code for v in standby) if standby else "none"
        det_summary = (
            f"Verified {len(standby)} standby alternative vehicle(s) ({standby_codes}). "
            f"Assigned vehicles remain viable on recalculated detour routes (telemetry: simulated_gps)."
        )
    else:
        det_summary = "No new vehicle assignments performed this cycle."

    reasoning, mode = await agenerate_agent_reasoning(
        agent_name="Fleet Intelligence Agent",
        context_prompt=f"Assignments={len(assignments)}",
        deterministic_summary=det_summary,
    )

    duration_ms = int((time.perf_counter() - t0) * 1000)
    completed = datetime.now(timezone.utc)

    return {
        "vehicle_assignments": assignments,
        "execution_records": [
            {
                "agent_name": "fleet_intelligence",
                "workflow_type": state["workflow_type"],
                "status": "SUCCESS",
                "execution_mode": mode,
                "current_task": "Fleet availability check & capacity-aware vehicle assignment",
                "input_summary": f"Allocations pending vehicle={len(state.get('inventory_allocations', []))}",
                "output_summary": reasoning,
                "structured_output_json": {
                    "assigned_count": len(assignments),
                    "vehicles_assigned": [a["vehicle_code"] for a in assignments],
                    "gps_source": "simulated_gps",
                    "tools": [t.name for t in AGENT_TOOLS],
                },
                "duration_ms": duration_ms,
                "started_at": started,
                "completed_at": completed,
            }
        ],
        "agent_messages": [
            {
                "sender_agent": "fleet_intelligence",
                "recipient_agent": "route_optimisation",
                "message_type": "VEHICLE_ASSIGNED",
                "summary": det_summary,
                "payload_json": {
                    "assignments": [
                        {
                            "vehicle_code": a["vehicle_code"],
                            "warehouse_code": a["warehouse_code"],
                            "destination": a["destination_name"],
                        }
                        for a in assignments
                    ]
                },
            }
        ],
    }
