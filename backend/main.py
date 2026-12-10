from app.main import app, ensure_db_ready

ensure_db_ready()

__all__ = ["app"]
