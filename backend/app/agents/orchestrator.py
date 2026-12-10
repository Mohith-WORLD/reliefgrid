import time
from datetime import datetime, timezone
from typing import Any, Dict, List

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from app.agents.demand_assessment import demand_assessment_node
from app.agents.disaster_intelligence import disaster_intelligence_node
from app.agents.fleet_intelligence import fleet_intelligence_node
from app.agents.route_optimisation import route_optimisation_node
from app.agents.state import OperationalState
from app.agents.supply_chain import supply_chain_node
from app.agents.tools import coordinate_relief_dispatch_tool
from app.models import Delivery, DeliveryItem, EmergencyRequest, Route, Vehicle
from app.services.llm import agenerate_agent_reasoning


AGENT_TOOLS = [coordinate_relief_dispatch_tool]


async def orchestrator_plan_node(state: OperationalState, config: RunnableConfig) -> Dict[str, Any]:
    """Agent 6 (Entry): Determines orchestration workflow path and dispatches specialists."""
    started = datetime.now(timezone.utc)
    wf = state["workflow_type"]
    directive = (
        "Disruption detected: initiating dynamic replanning sequence across Disaster Intelligence -> Route Optimisation -> Supply/Fleet check."
        if wf == "DYNAMIC_REPLANNING"
        else "Emergency intake active: coordinating full 6-agent response pipeline."
    )
    return {
        "agent_messages": [
            {
                "sender_agent": "emergency_orchestrator",
                "recipient_agent": "disaster_intelligence",
                "message_type": "COORDINATION_DIRECTIVE",
                "summary": directive,
                "payload_json": {"workflow_type": wf, "run_id": state["run_id"]},
            }
        ],
    }


def _route_after_disaster_intel(state: OperationalState) -> str:
    if state["workflow_type"] == "DYNAMIC_REPLANNING":
        return "route_optimisation"
    return "demand_assessment"


def _route_after_route_optimisation(state: OperationalState) -> str:
    if state["workflow_type"] == "DYNAMIC_REPLANNING":
        return "supply_chain"
    return "orchestrator_commit"


def _route_after_fleet_intelligence(state: OperationalState) -> str:
    if state["workflow_type"] == "DYNAMIC_REPLANNING":
        return "orchestrator_commit"
    return "route_optimisation"


async def orchestrator_commit_node(state: OperationalState, config: RunnableConfig) -> Dict[str, Any]:
    """
    Agent 6 (Commit): Creates Delivery orders (PENDING_APPROVAL for human dispatch gate),
    persists DeliveryItems and active Route records, and summarises swarm execution.
    """
    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    db = config["configurable"]["db"]

    created_deliveries: List[Dict[str, Any]] = []
    existing_count = db.query(Delivery).count()

    for idx, plan in enumerate(state.get("route_plans", []), start=1):
        order_code = f"ORD-{existing_count + idx:03d}"
        route_data = plan["route"]

        delivery = Delivery(
            order_code=order_code,
            request_id=plan["request_id"],
            warehouse_id=plan["warehouse_id"],
            vehicle_id=plan["vehicle_id"],
            destination_name=plan["destination_name"],
            destination_lat=plan["destination_lat"],
            destination_lng=plan["destination_lng"],
            status="PENDING_APPROVAL",
            approval_status="PENDING",
            eta_minutes=route_data["estimated_duration_min"],
            progress_pct=0.0,
            notes=(
                f"Prepared by RELIEFGRID Swarm ({plan['warehouse_code']} -> {plan['destination_name']} "
                f"via {plan['vehicle_code']}). Awaiting human dispatch approval."
            ),
        )
        db.add(delivery)
        db.flush()

        item = DeliveryItem(
            delivery_id=delivery.id,
            inventory_id=plan["inventory_id"],
            supply_category=plan["supply_category"],
            quantity_reserved=plan["quantity_allocated"],
            quantity_delivered=0,
            status="RESERVED",
        )
        db.add(item)

        route = Route(
            delivery_id=delivery.id,
            route_code=f"{order_code}-R1",
            origin_lat=plan["warehouse_lat"],
            origin_lng=plan["warehouse_lng"],
            destination_lat=plan["destination_lat"],
            destination_lng=plan["destination_lng"],
            waypoints_json=route_data["waypoints"],
            road_segment_ids_json=route_data["road_segment_ids"],
            distance_km=route_data["distance_km"],
            estimated_duration_min=route_data["estimated_duration_min"],
            risk_score=route_data["risk_score"],
            risk_level=route_data["risk_level"],
            hazards_encountered_json=route_data["hazards_encountered"],
            routing_provider=route_data["routing_provider"],
            is_active=True,
            version=1,
            advisory_note=route_data["advisory_note"],
        )
        db.add(route)

        vehicle = db.query(Vehicle).filter(Vehicle.id == plan["vehicle_id"]).first()
        if vehicle:
            vehicle.current_delivery_id = delivery.id
            vehicle.status = "ASSIGNED"

        req_obj = db.query(EmergencyRequest).filter(EmergencyRequest.id == plan["request_id"]).first()
        if req_obj:
            req_obj.status = "DISPATCH_PENDING_APPROVAL"

        created_deliveries.append(
            {
                "delivery_id": delivery.id,
                "order_code": order_code,
                "request_code": plan["request_code"],
                "warehouse_code": plan["warehouse_code"],
                "vehicle_code": plan["vehicle_code"],
                "destination_name": plan["destination_name"],
                "distance_km": route_data["distance_km"],
                "eta_minutes": route_data["estimated_duration_min"],
            }
        )

    db.flush()

    rerouted = state.get("rerouted_deliveries", [])
    summary_parts = []
    if created_deliveries:
        summary_parts.append(
            f"Coordinated {len(created_deliveries)} relief order(s) ({', '.join(d['order_code'] for d in created_deliveries)}) "
            "with reserved inventory, assigned fleet, and risk-aware routes; held at human dispatch approval gate."
        )
    if rerouted:
        summary_parts.append(
            f"Completed dynamic replanning for {len(rerouted)} active delivery(s): "
            f"{', '.join(r['order_code'] for r in rerouted)}."
        )
    if not summary_parts:
        summary_parts.append("Orchestration cycle completed; no new orders created or reroutes required.")

    det_summary = " ".join(summary_parts)
    reasoning, mode = await agenerate_agent_reasoning(
        agent_name="Emergency Orchestrator Agent",
        context_prompt=f"Created={len(created_deliveries)}, Rerouted={len(rerouted)}, Workflow={state['workflow_type']}",
        deterministic_summary=det_summary,
    )

    duration_ms = int((time.perf_counter() - t0) * 1000)
    completed = datetime.now(timezone.utc)

    events = []
    if created_deliveries:
        events.append(
            {
                "event_type": "DISPATCH_APPROVAL_REQUIRED",
                "severity": "WARNING",
                "title": f"{len(created_deliveries)} Relief Order(s) Ready for Dispatch Approval",
                "description": det_summary,
                "entity_type": "delivery",
                "entity_id": created_deliveries[0]["order_code"],
                "data_source": "OPERATIONAL_DB",
            }
        )

    return {
        "created_deliveries": created_deliveries,
        "orchestrator_summary": reasoning,
        "execution_records": [
            {
                "agent_name": "emergency_orchestrator",
                "workflow_type": state["workflow_type"],
                "status": "SUCCESS",
                "execution_mode": mode,
                "current_task": "Swarm state reconciliation & relief order coordination",
                "input_summary": f"Workflow={state['workflow_type']}, route_plans={len(state.get('route_plans', []))}",
                "output_summary": reasoning,
                "structured_output_json": {
                    "created_orders": [d["order_code"] for d in created_deliveries],
                    "rerouted_orders": [r["order_code"] for r in rerouted],
                    "human_approval_gate": True,
                    "tools": [t.name for t in AGENT_TOOLS],
                },
                "duration_ms": duration_ms,
                "started_at": started,
                "completed_at": completed,
            }
        ],
        "agent_messages": [
            {
                "sender_agent": "emergency_orchestrator",
                "recipient_agent": "human_commander",
                "message_type": "COORDINATION_DIRECTIVE",
                "summary": reasoning,
                "payload_json": {
                    "created_deliveries": created_deliveries,
                    "rerouted_deliveries": rerouted,
                },
            }
        ],
        "operational_events": events,
    }


def build_relief_graph():
    """Construct and compile the 6-agent LangGraph StateGraph."""
    builder = StateGraph(OperationalState)

    builder.add_node("orchestrator_plan", orchestrator_plan_node)
    builder.add_node("disaster_intelligence", disaster_intelligence_node)
    builder.add_node("demand_assessment", demand_assessment_node)
    builder.add_node("supply_chain", supply_chain_node)
    builder.add_node("fleet_intelligence", fleet_intelligence_node)
    builder.add_node("route_optimisation", route_optimisation_node)
    builder.add_node("orchestrator_commit", orchestrator_commit_node)

    builder.add_edge(START, "orchestrator_plan")
    builder.add_edge("orchestrator_plan", "disaster_intelligence")

    builder.add_conditional_edges(
        "disaster_intelligence",
        _route_after_disaster_intel,
        {
            "demand_assessment": "demand_assessment",
            "route_optimisation": "route_optimisation",
        },
    )

    builder.add_edge("demand_assessment", "supply_chain")
    builder.add_edge("supply_chain", "fleet_intelligence")

    builder.add_conditional_edges(
        "fleet_intelligence",
        _route_after_fleet_intelligence,
        {
            "route_optimisation": "route_optimisation",
            "orchestrator_commit": "orchestrator_commit",
        },
    )

    builder.add_conditional_edges(
        "route_optimisation",
        _route_after_route_optimisation,
        {
            "supply_chain": "supply_chain",
            "orchestrator_commit": "orchestrator_commit",
        },
    )

    builder.add_edge("orchestrator_commit", END)

    return builder.compile()


relief_swarm_graph = build_relief_graph()
