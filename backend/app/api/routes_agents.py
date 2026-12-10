from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.orchestrator import relief_swarm_graph
from app.agents.runner import run_swarm_workflow
from app.database import get_db
from app.security import enforce_llm_rate_limit, require_commander_access
from app.models import AgentExecution, AgentMessage
from app.schemas import AgentExecutionRead, AgentMessageRead

router = APIRouter(prefix="/api/agents", tags=["Multi-Agent Operations"])


AGENT_CATALOG = [
    {
        "agent_name": "disaster_intelligence",
        "display_name": "Disaster Intelligence Agent",
        "responsibility": "Monitors Open-Meteo weather telemetry, processes emergency alerts, and maintains geospatial hazard zones & road closures.",
        "tools": ["fetch_weather_for_location", "query_hazard_zones", "record_road_disruption_hazard"],
    },
    {
        "agent_name": "demand_assessment",
        "display_name": "Demand Assessment Agent",
        "responsibility": "Analyses incoming relief supply requests, calculates severity/population/category priority scores, and highlights underserved zones.",
        "tools": ["list_pending_requests", "compute_demand_priority_tool", "update_request_priorities"],
    },
    {
        "agent_name": "supply_chain",
        "display_name": "Supply Chain Intelligence Agent",
        "responsibility": "Discovers regional suppliers & warehouses, prevents over-allocation, and reserves verified inventory atomically.",
        "tools": ["discover_regional_suppliers", "check_warehouse_inventory", "reserve_warehouse_stock_tool"],
    },
    {
        "agent_name": "fleet_intelligence",
        "display_name": "Fleet Intelligence Agent",
        "responsibility": "Tracks simulated GPS vehicle locations, verifies payload capacities, and assigns available vehicles without overlaps.",
        "tools": ["list_available_vehicles", "match_vehicle_to_load", "assign_fleet_vehicle_tool"],
    },
    {
        "agent_name": "route_optimisation",
        "display_name": "Route Optimisation Agent",
        "responsibility": "Computes risk-aware road routes via OSRM & NetworkX avoiding active disruptions and flood hazard corridors.",
        "tools": ["inspect_active_disruptions", "calculate_detour_route_tool", "recalculate_delivery_route"],
    },
    {
        "agent_name": "emergency_orchestrator",
        "display_name": "Emergency Orchestrator Agent",
        "responsibility": "Coordinates all specialist agents via LangGraph shared state, resolves resource conflicts, enforces human dispatch approval, and triggers replanning.",
        "tools": ["coordinate_relief_dispatch_tool", "langgraph_state_router"],
    },
]


class RunWorkflowRequest(BaseModel):
    workflow_type: str = "INITIAL_RESPONSE"
    incident_id: Optional[int] = None
    prefer_osrm: bool = True


@router.get("/status")
def get_agents_status(db: Session = Depends(get_db)):
    agents = []
    for meta in AGENT_CATALOG:
        latest = (
            db.query(AgentExecution)
            .filter(AgentExecution.agent_name == meta["agent_name"])
            .order_by(AgentExecution.id.desc())
            .first()
        )
        total_runs = (
            db.query(AgentExecution)
            .filter(AgentExecution.agent_name == meta["agent_name"])
            .count()
        )
        agents.append(
            {
                **meta,
                "status": latest.status if latest else "IDLE",
                "execution_mode": latest.execution_mode if latest else "STANDBY",
                "current_task": latest.current_task if latest else "Awaiting operational trigger",
                "last_execution_time": latest.completed_at if latest else None,
                "latest_output": latest.output_summary if latest else "No executions recorded yet.",
                "duration_ms": latest.duration_ms if latest else 0,
                "total_runs": total_runs,
                "last_run_id": latest.run_id if latest else None,
            }
        )
    return {
        "agents": agents,
        "graph_nodes": list(relief_swarm_graph.get_graph().nodes.keys()),
        "graph_edges": [
            {"source": e.source, "target": e.target, "conditional": e.conditional}
            for e in relief_swarm_graph.get_graph().edges
        ],
    }


@router.get("/executions", response_model=List[AgentExecutionRead])
def list_agent_executions(
    limit: int = Query(default=60, ge=1, le=300),
    agent_name: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(AgentExecution)
    if agent_name:
        q = q.filter(AgentExecution.agent_name == agent_name)
    return q.order_by(AgentExecution.id.desc()).limit(limit).all()


@router.get("/messages", response_model=List[AgentMessageRead])
def list_agent_messages(
    limit: int = Query(default=60, ge=1, le=300),
    db: Session = Depends(get_db),
):
    return db.query(AgentMessage).order_by(AgentMessage.id.desc()).limit(limit).all()


@router.post("/run", dependencies=[Depends(require_commander_access), Depends(enforce_llm_rate_limit)])
async def trigger_agent_workflow(payload: RunWorkflowRequest, db: Session = Depends(get_db)):
    return await run_swarm_workflow(
        db=db,
        workflow_type=payload.workflow_type,
        incident_id=payload.incident_id,
        prefer_osrm=payload.prefer_osrm,
    )
