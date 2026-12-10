from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    routes_agents,
    routes_dashboard,
    routes_deliveries,
    routes_fleet,
    routes_incidents,
    routes_requests,
    routes_simulation,
    routes_supply,
)
from app.config import get_settings
from app.database import SessionLocal, init_db
from app.services.simulation import seed_baseline_infrastructure, sim_controller
from app.websocket_manager import ws_manager


_db_initialized = False


def ensure_db_ready() -> None:
    global _db_initialized
    if _db_initialized:
        return
    init_db()
    db = SessionLocal()
    try:
        seed_baseline_infrastructure(db)
        _db_initialized = True
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_db_ready()
    yield
    sim_controller.stop()


settings = get_settings()

app = FastAPI(
    title="RELIEFGRID API",
    description="Autonomous Emergency Response & Supply Chain Logistics Swarm",
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _security_and_db_middleware(request: Request, call_next):
    ensure_db_ready()
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: https://*.basemaps.cartocdn.com https://*.tile.openstreetmap.org; "
        "connect-src 'self' ws: wss:; "
        "font-src 'self' data:; "
        "frame-ancestors 'none'"
    )
    return response


app.include_router(routes_dashboard.router)
app.include_router(routes_incidents.router)
app.include_router(routes_requests.router)
app.include_router(routes_supply.router)
app.include_router(routes_fleet.router)
app.include_router(routes_deliveries.router)
app.include_router(routes_agents.router)
app.include_router(routes_simulation.router)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "database_dialect": "sqlite" if settings.database_url.startswith("sqlite") else "postgresql",
        "gemini_configured": settings.has_gemini_key,
        "commander_auth_enabled": settings.has_commander_token,
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        await websocket.send_json(
            {
                "event": "connected",
                "data": sim_controller.status_dict(),
            }
        )
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception:
        await ws_manager.disconnect(websocket)
