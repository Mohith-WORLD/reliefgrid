# RELIEFGRID
### Autonomous Emergency Response & Supply Chain Logistics Swarm

> **When infrastructure fails, intelligence takes over.**

RELIEFGRID is an operational multi-agent emergency response and supply chain coordination prototype built with **LangGraph**, **FastAPI**, **NetworkX / OSRM**, **Open-Meteo**, **SQLAlchemy**, and **React + TypeScript + Leaflet**.

---

## 1. Problem Statement & Proposed Solution

During floods and natural disasters, coordinating essential relief supplies breaks down due to flooded roads, fragmented supplier visibility, rapidly shifting demand, and static routing.

RELIEFGRID solves this with a **6-agent collaborative LangGraph swarm** operating over a persistent relational operational database, real-time WebSockets, a risk-aware road-network router, and a human-in-the-loop dispatch approval gate:

`Emergency Detection → Demand Assessment → Supply Discovery → Inventory Reservation → Fleet Assignment → Route Optimisation → Human Dispatch Approval → Simulated GPS Tracking → Dynamic Replanning → Delivery Completion`

---

## 2. Multi-Agent Architecture (LangGraph)

RELIEFGRID compiles a `langgraph.graph.StateGraph` over a shared `OperationalState` (`backend/app/agents/state.py`):

1. **Disaster Intelligence Agent** (`disaster_intelligence.py`) — Queries Open-Meteo atmospheric telemetry (`open_meteo_live` with clearly labelled `simulated_fallback`), evaluates ground incident reports, affected flood zones, and road disruptions. Never treats weather telemetry alone as confirmed flooding.
2. **Demand Assessment Agent** (`demand_assessment.py`) — Scores and ranks emergency requests by urgency, supply criticality (`medicines`, `drinking_water`, `first_aid_kits`, etc.), population affected, flood-zone overlap, and distance to nearest warehouse.
3. **Supply Chain Intelligence Agent** (`supply_chain.py`) — Discovers regional suppliers and warehouses, prevents over-allocation via strict DB constraints (`reserved_quantity <= total_quantity`), and reserves stock atomically.
4. **Fleet Intelligence Agent** (`fleet_intelligence.py`) — Checks vehicle availability, category, payload capacity (`capacity_units >= load`), and proximity, preventing overlapping delivery assignments (`simulated_gps`).
5. **Route Optimisation Agent** (`route_optimisation.py`) — Computes multi-waypoint road routes via OSRM (when clear) or NetworkX hazard-avoidance routing (`networkx_hazard_avoidance`), avoiding active `RoadDisruption` segments and penalising `AffectedZone` corridors. Routes are explicitly labelled as risk-aware planning recommendations, never guaranteed safe.
6. **Emergency Orchestrator Agent** (`orchestrator.py`) — Routes the LangGraph workflow conditionally between `INITIAL_RESPONSE` / `NEW_REQUEST` and `DYNAMIC_REPLANNING`, reconciles assignments, enforces the **human dispatch approval gate** (`PENDING_APPROVAL`), and persists full audit logs.

### LangGraph Execution Paths
- **Initial / New Request:** `START → orchestrator_plan → disaster_intelligence → demand_assessment → supply_chain → fleet_intelligence → route_optimisation → orchestrator_commit → END`
- **Dynamic Replanning:** `START → orchestrator_plan → disaster_intelligence → route_optimisation → supply_chain → fleet_intelligence → orchestrator_commit → END`

---

## 3. Technology Stack

- **Multi-Agent Swarm:** LangGraph (`StateGraph`), `langchain-core`, optional Google Gemini (`google-genai`) + deterministic fallbacks
- **Backend:** Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2.0, FastAPI WebSockets
- **Database:** SQLite default (`reliefgrid.db`), PostgreSQL / Supabase compatible via `DATABASE_URL`
- **Routing & Telemetry:** NetworkX road topology graph, OSRM public API integration, Open-Meteo weather API
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Leaflet & React-Leaflet, Recharts, Lucide Icons

---

## 4. Database Design (14 Relational Models)

Implemented in `backend/app/models.py`:
`Incident`, `AffectedZone`, `EmergencyRequest`, `Supplier`, `Warehouse`, `Inventory`, `Vehicle`, `Delivery`, `DeliveryItem`, `Route`, `RoadDisruption`, `AgentExecution`, `AgentMessage`, `OperationalEvent`.

---

## 5. Setup & Execution Instructions

### Prerequisites
- Python 3.11+
- Node.js 20+ / npm

### Environment Variables
Copy `.env.example` to `.env` in the project root (`reliefgrid/.env`):
```env
DATABASE_URL=sqlite:///./reliefgrid.db
GEMINI_API_KEY=          # Optional; deterministic fallback runs if blank
GEMINI_MODEL=gemini-2.5-flash
OPEN_METEO_URL=https://api.open-meteo.com/v1/forecast
OSRM_BASE_URL=https://router.project-osrm.org
SIMULATION_TICK_SECONDS=1.5
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

### Run Backend
```powershell
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Run Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## 6. Hackathon Demonstration Flow

1. Click **`START FLOOD EMERGENCY SIMULATION`** in the top bar:
   - Seeds the Hyderabad flood corridor (3 affected flood zones, 3 regional suppliers, 3 warehouses, 6 simulated GPS vehicles, 4 emergency requests).
   - Executes all 6 LangGraph agents and stages 4 coordinated relief orders at the **Human Dispatch Approval Gate**.
2. Click **`Approve & Dispatch All Pending`** in the approval banner (or approve orders individually on the Command Centre):
   - Orders transition to `IN_TRANSIT` and vehicles move continuously along real road corridors on the **Live Emergency Map**.
3. Click **`SIMULATE ROAD DISRUPTION`** (or click any road segment directly on the Live Map):
   - Injects a flood road closure onto an active delivery corridor.
   - Automatically runs `DYNAMIC_REPLANNING` across the LangGraph swarm.
   - Impairs routes recalculate (`v2`, status `REROUTED`) around the blocked road, updating the map and **AI Agent Operations** feed via WebSockets without page reload.
4. Use **Pause / Resume / Step / Reset** or submit custom requests in **Emergency Requests** and inspect stock adjustments in **Supply Chain**.

---

## 7. Automated Tests

### Backend (`pytest`)
```powershell
cd backend
pip install -r requirements-dev.txt
python -m pytest -v
```
Tests cover:
- Weather API failure fallback (`test_agents.py`)
- 6-agent LangGraph collaboration & structured message persistence (`test_agents.py`)
- Inventory over-allocation prevention, vehicle constraints, & rejection rollback (`test_inventory_fleet.py`)
- NetworkX hazard-avoidance routing & dynamic road-disruption rerouting (`test_routing_disruption.py`)
- Security headers, strict CORS, optional `X-Commander-Token` guard, & async Gemini timeout fallback (`test_security_and_llm.py`)
- Full end-to-end REST workflow (`test_workflow_api.py`)

### Frontend (`vitest`)
```powershell
cd frontend
npm test
```

---

## 8. API Documentation

Interactive OpenAPI/Swagger documentation is served automatically at `http://127.0.0.1:8000/docs`.

Key endpoints:
- `GET /api/health`
- `GET /api/dashboard/stats`, `GET /api/dashboard/events`, `GET /api/dashboard/weather`
- `GET/POST /api/incidents`, `GET /api/affected-zones`
- `GET/POST /api/requests`, `PATCH /api/requests/{id}`, `POST /api/requests/reprioritise`
- `GET /api/suppliers`, `GET /api/warehouses`, `GET /api/inventory`, `PATCH /api/inventory/{id}`
- `GET /api/vehicles`, `GET /api/deliveries`, `POST /api/deliveries/{id}/approve`, `POST /api/deliveries/approve-all`
- `GET /api/routes`, `GET /api/road-segments`, `GET/POST /api/disruptions`, `POST /api/disruptions/{id}/resolve`
- `GET /api/agents/status`, `GET /api/agents/executions`, `GET /api/agents/messages`, `POST /api/agents/run`
- `POST /api/simulation/start`, `POST /api/simulation/pause`, `POST /api/simulation/resume`, `POST /api/simulation/step`, `POST /api/simulation/disruption`, `POST /api/simulation/reset`
- `WS /ws`

---

## 9. Limitations & Future Improvements

- **Simulated Telemetry & Prototype Scope:** Vehicle GPS coordinates (`simulated_gps`) and regional warehouse inventories are simulated for emergency planning demonstration; real deployments require live IoT/GPS telematics and ERP integration.
- **Road Graph Granularity:** Local fallback routing uses a 21-node / 33-segment Hyderabad arterial topology; production scale would ingest full OpenStreetMap PBF/Overpass road graphs into PostGIS + pgRouting.
- **Human Dispatch Gate:** All relief orders require explicit human approval before dispatch, aligned with operational safety guidelines.
