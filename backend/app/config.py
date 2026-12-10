import os
from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _default_database_url() -> str:
    if os.environ.get("VERCEL"):
        return "sqlite:////tmp/reliefgrid.db"
    return f"sqlite:///{(BACKEND_DIR / 'reliefgrid.db').as_posix()}"


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "RELIEFGRID"
    app_version: str = "1.0.0"
    database_url: str = _default_database_url()
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    open_meteo_url: str = "https://api.open-meteo.com/v1/forecast"
    osrm_base_url: str = "https://router.project-osrm.org"
    simulation_tick_seconds: float = 1.5
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    external_api_timeout_seconds: float = 4.0
    llm_timeout_seconds: float = 6.0
    commander_access_token: str = ""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
        for env_key in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
            host = os.environ.get(env_key, "").strip()
            if host:
                url = host if host.startswith("http") else f"https://{host}"
                if url not in origins:
                    origins.append(url)
        return origins

    @property
    def has_gemini_key(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def has_commander_token(self) -> bool:
        return bool(self.commander_access_token and self.commander_access_token.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
