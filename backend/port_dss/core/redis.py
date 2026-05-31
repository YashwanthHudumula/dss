"""
port_dss.core.redis
───────────────────
Async Redis client with connection pool.
Provides typed helpers for the live schedule state cache and pub/sub.
"""
import json
from typing import Any

import redis.asyncio as aioredis
from redis.asyncio import Redis

from port_dss.core.config import settings

# ── Connection pool (shared across all coroutines in this process) ────────────
_pool: Redis | None = None


async def get_redis() -> Redis:
    """
    Return the shared Redis connection (lazy-initialized).
    FastAPI dependency or direct import – both patterns work.
    """
    global _pool
    if _pool is None:
        _pool = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
            max_connections=20,
        )
    return _pool


async def close_redis() -> None:
    """Close the connection pool on application shutdown."""
    global _pool
    if _pool is not None:
        await _pool.aclose()
        _pool = None


# ── Typed key helpers ─────────────────────────────────────────────────────────

class LiveStateKeys:
    """Centralised key definitions prevent typos across the codebase."""

    @staticmethod
    def berth_schedule() -> str:
        return "live:berth:schedule"

    @staticmethod
    def truck_queue() -> str:
        return "live:truck:queue"

    @staticmethod
    def crane_status() -> str:
        return "live:crane:status"

    @staticmethod
    def last_run_id() -> str:
        return "live:schedule:last_run_id"

    @staticmethod
    def kpi_snapshot() -> str:
        return "live:kpi:snapshot"


# ── Pub/Sub channel names ─────────────────────────────────────────────────────

class Channels:
    SCHEDULE_UPDATE = "channel:schedule_update"
    BERTH_CONFLICT  = "channel:berth_conflict"
    TRUCK_GATE_EVENT = "channel:truck_gate"
    CRANE_STATUS    = "channel:crane_status"
    ALERT           = "channel:alert"


# ── Convenience wrappers ──────────────────────────────────────────────────────

async def cache_set(key: str, value: Any, ttl: int = settings.REDIS_LIVE_STATE_TTL) -> None:
    """Serialise value to JSON and store with TTL."""
    r = await get_redis()
    await r.setex(key, ttl, json.dumps(value, default=str))


async def cache_get(key: str) -> Any | None:
    """Retrieve and deserialise a cached JSON value; returns None on miss."""
    r = await get_redis()
    raw = await r.get(key)
    if raw is None:
        return None
    return json.loads(raw)


async def publish(channel: str, payload: dict) -> None:
    """Publish a JSON message to a Redis pub/sub channel."""
    r = await get_redis()
    await r.publish(channel, json.dumps(payload, default=str))
