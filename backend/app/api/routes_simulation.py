from typing import Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import enforce_llm_rate_limit, require_commander_access
from app.schemas import SimulationControlResponse
from app.services.simulation import (
    reset_all_operational_data,
    sim_controller,
    start_flood_emergency_simulation,
    trigger_road_disruption_and_replan,
)
from app.websocket_manager import ws_manager

router = APIRouter(prefix="/api/simulation", tags=["Simulation"])


class StartSimulationRequest(BaseModel):
    auto_approve: bool = False


class SimulateDisruptionRequest(BaseModel):
    road_segment_id: Optional[str] = None
    description: Optional[str] = None


@router.get("/status", response_model=SimulationControlResponse)
def get_simulation_status():
    st = sim_controller.status_dict()
    return SimulationControlResponse(
        status="RUNNING" if st["simulation_running"] and not st["simulation_paused"] else ("PAUSED" if st["simulation_paused"] else "STOPPED"),
        simulation_running=st["simulation_running"],
        simulation_paused=st["simulation_paused"],
        simulation_tick=st["simulation_tick"],
        message="Simulation status retrieved.",
        details=st,
    )


@router.post("/start", response_model=SimulationControlResponse, dependencies=[Depends(require_commander_access), Depends(enforce_llm_rate_limit)])
async def start_simulation(
    payload: StartSimulationRequest = StartSimulationRequest(),
    db: Session = Depends(get_db),
):
    result = await start_flood_emergency_simulation(db=db, auto_approve=payload.auto_approve)
    st = sim_controller.status_dict()
    return SimulationControlResponse(
        status="STARTED",
        simulation_running=st["simulation_running"],
        simulation_paused=st["simulation_paused"],
        simulation_tick=st["simulation_tick"],
        run_id=result.get("run_id"),
        message="Flood emergency simulation started and 6-agent LangGraph workflow executed.",
        details=result,
    )


@router.post("/pause", response_model=SimulationControlResponse, dependencies=[Depends(require_commander_access)])
async def pause_simulation():
    sim_controller.pause()
    st = sim_controller.status_dict()
    await ws_manager.broadcast("simulation_control", st)
    return SimulationControlResponse(
        status="PAUSED",
        simulation_running=st["simulation_running"],
        simulation_paused=st["simulation_paused"],
        simulation_tick=st["simulation_tick"],
        message="Simulation paused.",
    )


@router.post("/resume", response_model=SimulationControlResponse, dependencies=[Depends(require_commander_access)])
async def resume_simulation():
    sim_controller.resume()
    st = sim_controller.status_dict()
    await ws_manager.broadcast("simulation_control", st)
    return SimulationControlResponse(
        status="RESUMED",
        simulation_running=st["simulation_running"],
        simulation_paused=st["simulation_paused"],
        simulation_tick=st["simulation_tick"],
        message="Simulation resumed.",
    )


@router.post("/step", response_model=SimulationControlResponse, dependencies=[Depends(require_commander_access)])
async def step_simulation(db: Session = Depends(get_db)):
    step_res = await sim_controller.step_once(db)
    st = sim_controller.status_dict()
    return SimulationControlResponse(
        status="STEPPED",
        simulation_running=st["simulation_running"],
        simulation_paused=st["simulation_paused"],
        simulation_tick=st["simulation_tick"],
        message=f"Advanced simulation tick {step_res['tick']} ({step_res['moved']} vehicle(s) moved, {step_res['completed']} delivered).",
        details=step_res,
    )


@router.post("/disruption", response_model=SimulationControlResponse, dependencies=[Depends(require_commander_access), Depends(enforce_llm_rate_limit)])
async def simulate_road_disruption(
    payload: SimulateDisruptionRequest = SimulateDisruptionRequest(),
    db: Session = Depends(get_db),
):
    result = await trigger_road_disruption_and_replan(
        db=db,
        road_segment_id=payload.road_segment_id,
        description=payload.description,
        trigger_replan=True,
    )
    st = sim_controller.status_dict()
    replan = result.get("replan_workflow") or {}
    return SimulationControlResponse(
        status="DISRUPTION_REPLANNED",
        simulation_running=st["simulation_running"],
        simulation_paused=st["simulation_paused"],
        simulation_tick=st["simulation_tick"],
        run_id=replan.get("run_id"),
        message=f"Road disruption injected on {result['disruption']['road_name']} and dynamic replanning executed.",
        details=result,
    )


@router.post("/reset", response_model=SimulationControlResponse, dependencies=[Depends(require_commander_access)])
async def reset_simulation(db: Session = Depends(get_db)):
    sim_controller.stop()
    async with sim_controller._lock:
        reset_all_operational_data(db)
    st = sim_controller.status_dict()
    await ws_manager.broadcast("simulation_reset", st)
    return SimulationControlResponse(
        status="RESET",
        simulation_running=st["simulation_running"],
        simulation_paused=st["simulation_paused"],
        simulation_tick=st["simulation_tick"],
        message="Simulation and operational database reset to clean baseline.",
    )
