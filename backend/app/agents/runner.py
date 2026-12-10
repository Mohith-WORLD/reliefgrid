import uuid
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.agents.orchestrator import relief_swarm_graph
from app.agents.state import OperationalState
from app.models import AgentExecution, AgentMessage, OperationalEvent
from app.websocket_manager import ws_manager


async def run_swarm_workflow(
    db: Session,
    workflow_type: str = "INITIAL_RESPONSE",
    incident_id: Optional[int] = None,
    disruption_id: Optional[int] = None,
    prefer_osrm: bool = True,
    simulated_weather: bool = False,
) -> Dict[str, Any]:
    """
    Executes the compiled LangGraph multi-agent workflow, persists execution logs,
    inter-agent messages, and operational events, then broadcasts WebSocket updates.
    """
    run_id = f"RUN-{uuid.uuid4().hex[:10].upper()}"

    initial_state: OperationalState = {
        "run_id": run_id,
        "workflow_type": workflow_type,
        "incident_id": incident_id,
        "disruption_id": disruption_id,
        "prefer_osrm": prefer_osrm,
        "simulated_weather": simulated_weather,
        "weather_report": {},
        "active_incidents": [],
        "affected_zones": [],
        "active_disruptions": [],
        "prioritized_requests": [],
        "inventory_allocations": [],
        "unfulfilled_requests": [],
        "vehicle_assignments": [],
        "route_plans": [],
        "impacted_delivery_ids": [],
        "rerouted_deliveries": [],
        "replan_needs_reallocation": False,
        "created_deliveries": [],
        "orchestrator_summary": "",
        "agent_messages": [],
        "execution_records": [],
        "operational_events": [],
        "errors": [],
    }

    final_state = await relief_swarm_graph.ainvoke(
        initial_state,
        config={"configurable": {"db": db}},
    )

    for rec in final_state.get("execution_records", []):
        db.add(
            AgentExecution(
                run_id=run_id,
                agent_name=rec["agent_name"],
                workflow_type=rec["workflow_type"],
                status=rec["status"],
                execution_mode=rec["execution_mode"],
                current_task=rec["current_task"],
                input_summary=rec["input_summary"],
                output_summary=rec["output_summary"],
                structured_output_json=rec.get("structured_output_json"),
                error_message=rec.get("error_message"),
                duration_ms=rec.get("duration_ms", 0),
                started_at=rec["started_at"],
                completed_at=rec["completed_at"],
            )
        )

    for msg in final_state.get("agent_messages", []):
        db.add(
            AgentMessage(
                run_id=run_id,
                sender_agent=msg["sender_agent"],
                recipient_agent=msg["recipient_agent"],
                message_type=msg["message_type"],
                summary=msg["summary"],
                payload_json=msg.get("payload_json"),
            )
        )

    for ev in final_state.get("operational_events", []):
        db.add(
            OperationalEvent(
                event_type=ev["event_type"],
                severity=ev["severity"],
                title=ev["title"],
                description=ev["description"],
                entity_type=ev.get("entity_type"),
                entity_id=ev.get("entity_id"),
                data_source=ev.get("data_source", "OPERATIONAL_DB"),
            )
        )

    db.commit()

    # Broadcast real-time updates to connected UI clients
    await ws_manager.broadcast(
        "agent_workflow_completed",
        {
            "run_id": run_id,
            "workflow_type": workflow_type,
            "created_deliveries": final_state.get("created_deliveries", []),
            "rerouted_deliveries": final_state.get("rerouted_deliveries", []),
            "orchestrator_summary": final_state.get("orchestrator_summary", ""),
            "executions_count": len(final_state.get("execution_records", [])),
        },
    )

    if final_state.get("inventory_allocations"):
        await ws_manager.broadcast(
            "inventory_updated",
            {"allocations": final_state["inventory_allocations"]},
        )

    if final_state.get("rerouted_deliveries"):
        await ws_manager.broadcast(
            "route_changed",
            {"rerouted": final_state["rerouted_deliveries"]},
        )

    return {
        "run_id": run_id,
        "workflow_type": workflow_type,
        "weather_report": final_state.get("weather_report", {}),
        "created_deliveries": final_state.get("created_deliveries", []),
        "rerouted_deliveries": final_state.get("rerouted_deliveries", []),
        "unfulfilled_requests": final_state.get("unfulfilled_requests", []),
        "orchestrator_summary": final_state.get("orchestrator_summary", ""),
        "executions_count": len(final_state.get("execution_records", [])),
        "messages_count": len(final_state.get("agent_messages", [])),
    }
