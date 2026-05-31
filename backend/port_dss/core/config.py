"""
port_dss.core.config
────────────────────
All configuration is driven by environment variables (12-factor app).
"""
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── Application ─────────────────────────────────────────────────────────
    APP_NAME: str = "Port DSS"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = False
    SECRET_KEY: str = "change-me-in-production"
    ALLOWED_ORIGINS: list[str] = ["http://localhost:5173"]

    # ── Database ─────────────────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://portdss:portdss@localhost:5432/portdss"
    DATABASE_SYNC_URL: str = "postgresql+psycopg2://portdss:portdss@localhost:5432/portdss"
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20
    DATABASE_ECHO: bool = False

    # ── Redis ────────────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_LIVE_STATE_TTL: int = 3600

    # ── Optimization ─────────────────────────────────────────────────────────
    OPTIMIZATION_HORIZON_HOURS: int = 48
    SOLVER_TIME_LIMIT_SECONDS: int = 30
    OPTIMIZATION_CONCURRENCY: int = 2
    OBJ_WEIGHT_TRUCK_WAIT: float = 0.45
    OBJ_WEIGHT_BERTH_IDLE: float = 0.30
    OBJ_WEIGHT_CRANE_THROUGHPUT: float = 0.25

    # ── WebSocket ────────────────────────────────────────────────────────────
    WS_HEARTBEAT_INTERVAL: int = 30
    WS_MAX_CONNECTIONS_PER_CLIENT: int = 3

    # ── Auth ─────────────────────────────────────────────────────────────────
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # ── Logging ──────────────────────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: Literal["json", "console"] = "console"

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def parse_origins(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",")]
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings: Settings = get_settings()
