import time
from datetime import datetime, timezone
from typing import Any, Dict

from langchain_core.runnables import RunnableConfig

from app.agents.state import OperationalState
from app.agents.tools import reserve_warehouse_stock_tool, tool_discover_and_reserve_inventory
from app.services.llm import agenerate_agent_reasoning


AGENT_TOOLS = [reserve_warehouse_stock_tool]


async def supply_chain_node(state: OperationalState, config: RunnableConfig) -> Dict[str, Any]:
    """Agent 3: Discovers regional warehouses/suppliers and reserves stock atomically."""
    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    db = config["configurable"]["db"]

    blocked_ids = [d["road_segment_id"] for d in state.get("active_disruptions", []) if d.get("road_segment_id")]
    res = tool_discover_and_reserve_inventory(
        db=db,
        prioritized_requests=state.get("prioritized_requests", []),
        blocked_segment_ids=blocked_ids,
    )

    allocations = res["allocations"]
    unfulfilled = res["unfulfilled"]

    if allocations:
        wh_codes = sorted({a["warehouse_code"] for a in allocations})
        det_summary = (
            f"Verified {res['active_suppliers_count']} active supplier(s). Reserved stock across "
            f"{', '.join(wh_codes)} for {len(allocations)} relief allocation(s) without over-allocation."
        )
    elif state["workflow_type"] == "DYNAMIC_REPLANNING":
        from app.models import Warehouse, Inventory
        wh_count = db.query(Warehouse).filter(Warehouse.status == "OPERATIONAL").count()
        total_avail = sum(i.available_quantity for i in db.query(Inventory).all())
        det_summary = (
            f"Checked {wh_count} operational alternative warehouse(s) ({total_avail} total unreserved units available). "
            "Existing delivery reservations remain valid; no warehouse stock reallocation required."
        )
    else:
        det_summary = "No new inventory reservations required or available stock exhausted."

    if unfulfilled:
        det_summary += f" {len(unfulfilled)} request(s) flagged with stock shortfall."

    reasoning, mode = await agenerate_agent_reasoning(
        agent_name="Supply Chain Intelligence Agent",
        context_prompt=f"Allocations={len(allocations)}, Unfulfilled={len(unfulfilled)}",
        deterministic_summary=det_summary,
    )

    duration_ms = int((time.perf_counter() - t0) * 1000)
    completed = datetime.now(timezone.utc)

    events = []
    if allocations:
        events.append(
            {
                "event_type": "INVENTORY_RESERVED",
                "severity": "INFO",
                "title": f"Inventory Reserved ({len(allocations)} allocation(s))",
                "description": det_summary,
                "entity_type": "inventory",
                "entity_id": allocations[0]["warehouse_code"],
                "data_source": "OPERATIONAL_DB",
            }
        )

    return {
        "inventory_allocations": allocations,
        "unfulfilled_requests": unfulfilled,
        "execution_records": [
            {
                "agent_name": "supply_chain",
                "workflow_type": state["workflow_type"],
                "status": "SUCCESS",
                "execution_mode": mode,
                "current_task": "Regional inventory matching & atomic stock reservation",
                "input_summary": f"Requests queued={len(state.get('prioritized_requests', []))}",
                "output_summary": reasoning,
                "structured_output_json": {
                    "allocations_count": len(allocations),
                    "unfulfilled_count": len(unfulfilled),
                    "warehouses_selected": sorted({a["warehouse_code"] for a in allocations}),
                    "tools": [t.name for t in AGENT_TOOLS],
                },
                "duration_ms": duration_ms,
                "started_at": started,
                "completed_at": completed,
            }
        ],
        "agent_messages": [
            {
                "sender_agent": "supply_chain",
                "recipient_agent": "fleet_intelligence",
                "message_type": "INVENTORY_RESERVED",
                "summary": det_summary,
                "payload_json": {
                    "allocations": [
                        {
                            "request_code": a["request_code"],
                            "warehouse_code": a["warehouse_code"],
                            "supply_category": a["supply_category"],
                            "qty": a["quantity_allocated"],
                        }
                        for a in allocations
                    ]
                },
            }
        ],
        "operational_events": events,
    }
