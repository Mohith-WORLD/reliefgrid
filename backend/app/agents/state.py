import operator
from typing import Annotated, Any, Dict, List, Optional, TypedDict


class OperationalState(TypedDict):
    """Shared LangGraph operational state passed and mutated across all six RELIEFGRID agents."""

    run_id: str
    workflow_type: str  # INITIAL_RESPONSE | DYNAMIC_REPLANNING | NEW_REQUEST
    incident_id: Optional[int]
    disruption_id: Optional[int]
    prefer_osrm: bool
    simulated_weather: bool

    # Agent 1 outputs
    weather_report: Dict[str, Any]
    active_incidents: List[Dict[str, Any]]
    affected_zones: List[Dict[str, Any]]
    active_disruptions: List[Dict[str, Any]]

    # Agent 2 outputs
    prioritized_requests: List[Dict[str, Any]]

    # Agent 3 outputs
    inventory_allocations: List[Dict[str, Any]]
    unfulfilled_requests: List[Dict[str, Any]]

    # Agent 4 outputs
    vehicle_assignments: List[Dict[str, Any]]

    # Agent 5 outputs
    route_plans: List[Dict[str, Any]]
    impacted_delivery_ids: List[int]
    rerouted_deliveries: List[Dict[str, Any]]

    # Agent 6 coordination flags & outputs
    replan_needs_reallocation: bool
    created_deliveries: List[Dict[str, Any]]
    orchestrator_summary: str

    # Append-only audit channels across the graph
    agent_messages: Annotated[List[Dict[str, Any]], operator.add]
    execution_records: Annotated[List[Dict[str, Any]], operator.add]
    operational_events: Annotated[List[Dict[str, Any]], operator.add]
    errors: Annotated[List[str], operator.add]
