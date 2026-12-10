import time
from datetime import datetime, timezone
from typing import Any, Dict

from langchain_core.runnables import RunnableConfig

from app.agents.state import OperationalState
from app.agents.tools import compute_demand_priority_tool, tool_prioritize_emergency_requests
from app.services.llm import agenerate_agent_reasoning


AGENT_TOOLS = [compute_demand_priority_tool]


async def demand_assessment_node(state: OperationalState, config: RunnableConfig) -> Dict[str, Any]:
    """Agent 2: Analyses emergency requests and assigns priority scores."""
    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    db = config["configurable"]["db"]

    prioritized = tool_prioritize_emergency_requests(
        db=db,
        affected_zones=state.get("affected_zones", []),
    )

    if prioritized:
        top = prioritized[0]
        det_summary = (
            f"Prioritised {len(prioritized)} pending emergency request(s). "
            f"Highest priority: {top['request_code']} ({top['supply_category']} x{top['quantity_remaining']} "
            f"for {top['location_name']}, score={top['priority_score']})."
        )
    else:
        det_summary = "No unallocated emergency requests require prioritisation at this cycle."

    reasoning, mode = await agenerate_agent_reasoning(
        agent_name="Demand Assessment Agent",
        context_prompt=f"Prioritized {len(prioritized)} requests: {prioritized[:3]}",
        deterministic_summary=det_summary,
    )

    duration_ms = int((time.perf_counter() - t0) * 1000)
    completed = datetime.now(timezone.utc)

    return {
        "prioritized_requests": prioritized,
        "execution_records": [
            {
                "agent_name": "demand_assessment",
                "workflow_type": state["workflow_type"],
                "status": "SUCCESS",
                "execution_mode": mode,
                "current_task": "Request urgency scoring & underserved zone prioritisation",
                "input_summary": f"Evaluated pending requests against {len(state.get('affected_zones', []))} hazard zones.",
                "output_summary": reasoning,
                "structured_output_json": {
                    "prioritized_count": len(prioritized),
                    "ranked_codes": [r["request_code"] for r in prioritized],
                    "tools": [t.name for t in AGENT_TOOLS],
                },
                "duration_ms": duration_ms,
                "started_at": started,
                "completed_at": completed,
            }
        ],
        "agent_messages": [
            {
                "sender_agent": "demand_assessment",
                "recipient_agent": "supply_chain",
                "message_type": "DEMAND_PRIORITIZED",
                "summary": det_summary,
                "payload_json": {
                    "request_order": [
                        {
                            "request_code": r["request_code"],
                            "supply_category": r["supply_category"],
                            "qty": r["quantity_remaining"],
                            "score": r["priority_score"],
                        }
                        for r in prioritized
                    ]
                },
            }
        ],
    }
